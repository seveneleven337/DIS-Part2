"""Shared helpers for campus API tests."""

from dataclasses import dataclass, field
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine, select
from sqlalchemy.pool import StaticPool

from backend.campus.clients import (
    PeerRejectedError,
    PeerUnavailableError,
    UserNotFoundError,
    UsersApiUnavailableError,
    get_peer_client,
    get_users_client,
)
from backend.campus.config import CampusSettings
from backend.campus.main import create_campus_app
from backend.campus.models import (
    CampusBase,
    CopyStatus,
    OutboxEvent,
    PhysicalCopy,
)
from library_backend.security.service_tokens import create_service_token
from library_backend.security.tokens import create_access_token


TEST_JWT_SECRET = "test-signing-secret-key-with-at-least-32-bytes"


def build_campus_client(campus_id: str = "A", **settings_overrides) -> TestClient:
    """Create a campus API test client backed by in-memory SQLite."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    CampusBase.metadata.create_all(bind=engine)

    settings = CampusSettings(
        campus_id=campus_id,
        service_name=f"campus-{campus_id.lower()}-api-test",
        jwt_secret_key=SecretStr(TEST_JWT_SECRET),
        jwt_algorithm="HS256",
        access_token_expire_minutes=30,
        **settings_overrides,
    )

    app = create_campus_app(settings=settings, engine=engine)

    return TestClient(app)


def auth_headers(
    client: TestClient,
    role: str,
    campus: str | None = None,
    user_id: UUID | None = None,
) -> dict[str, str]:
    token = create_access_token(
        subject=str(user_id or uuid4()),
        role=role,
        settings=client.app.state.settings,
        campus=campus,
    )

    return {"Authorization": f"Bearer {token}"}


def insert_copy(
    client: TestClient,
    barcode: str | None = None,
    catalogue_book_id: UUID | None = None,
    status: CopyStatus = CopyStatus.AVAILABLE,
    shelf_location: str | None = "SHELF-1",
) -> PhysicalCopy:
    """Insert a copy directly into the campus database."""
    campus_id = client.app.state.settings.campus_id

    physical_copy = PhysicalCopy(
        catalogue_book_id=catalogue_book_id or uuid4(),
        barcode=barcode or f"{campus_id}-{uuid4().int % 1_000_000:06d}",
        status=status,
        shelf_location=shelf_location,
    )

    with client.app.state.session_factory() as session:
        session.add(physical_copy)
        session.commit()
        session.refresh(physical_copy)

    return physical_copy


@dataclass
class FakeUsersClient:
    """Stand-in for the Users API client.

    ``error`` (an exception instance) is raised instead of answering.
    ``events`` is shared with database listeners to check call ordering.
    """

    active: bool = True
    error: Exception | None = None
    calls: list[tuple[UUID, str]] = field(default_factory=list)
    events: list[str] = field(default_factory=list)

    def is_active(self, user_id: UUID, bearer_token: str) -> bool:
        self.calls.append((user_id, bearer_token))
        self.events.append("eligibility")

        if self.error is not None:
            raise self.error

        return self.active


def use_fake_users_client(
    client: TestClient,
    fake: FakeUsersClient | None = None,
) -> FakeUsersClient:
    fake = fake or FakeUsersClient()
    client.app.dependency_overrides[get_users_client] = lambda: fake

    return fake


def users_api_down() -> FakeUsersClient:
    return FakeUsersClient(error=UsersApiUnavailableError("down"))


def unknown_user() -> FakeUsersClient:
    return FakeUsersClient(error=UserNotFoundError("missing"))


def borrow(client: TestClient, barcode: str, user_id: UUID, headers):
    return client.post(
        "/api/campus/loans",
        json={"barcode": barcode, "user_id": str(user_id)},
        headers=headers,
    )


def get_copy_status(client: TestClient, copy_id: UUID) -> CopyStatus:
    with client.app.state.session_factory() as session:
        return session.get(PhysicalCopy, copy_id).status


def outbox_rows(client: TestClient) -> list[OutboxEvent]:
    with client.app.state.session_factory() as session:
        return list(
            session.scalars(select(OutboxEvent).order_by(OutboxEvent.id))
        )


def service_headers(client: TestClient, campus: str) -> dict[str, str]:
    """Headers a peer campus service would send."""
    token = create_service_token(campus, client.app.state.settings)

    return {"Authorization": f"Bearer {token}"}


@dataclass
class InProcessPeers:
    """Routes peer calls to other in-memory campus apps, like the network.

    Campuses listed in ``down`` behave as unreachable.
    """

    sender: str
    clients: dict[str, TestClient]
    down: set[str] = field(default_factory=set)

    def _post(self, campus_id: str, path: str, payload: dict):
        if campus_id in self.down or campus_id not in self.clients:
            raise PeerUnavailableError(f"campus {campus_id} unreachable")

        client = self.clients[campus_id]

        return client.post(
            path,
            json=payload,
            headers=service_headers(client, self.sender),
        )

    def send_event(self, campus_id: str, payload: dict) -> None:
        response = self._post(campus_id, "/api/campus/internal/events", payload)

        if response.status_code != 200:
            raise PeerUnavailableError(response.text)

    def forward_return(self, campus_id: str, payload: dict):
        response = self._post(campus_id, "/api/campus/internal/returns", payload)

        if response.status_code in (404, 409, 422):
            raise PeerRejectedError(
                response.status_code,
                response.json().get("detail", ""),
            )

        if response.status_code != 200:
            raise PeerUnavailableError(response.text)

        return response.json()


def use_peers(client: TestClient, peers) -> None:
    client.app.dependency_overrides[get_peer_client] = lambda: peers


def _peer_answer(response):
    """Turn a TestClient response into what PeerCampusClient would return or raise."""
    if response.status_code in (404, 409, 422):
        detail = response.json().get("detail", "")
        raise PeerRejectedError(response.status_code, str(detail))

    if response.status_code != 200:
        raise PeerUnavailableError(response.text)

    return response.json()


def _transfer_calls(peers: "InProcessPeers", campus_id: str, method: str, path: str, payload=None):
    if campus_id in peers.down or campus_id not in peers.clients:
        raise PeerUnavailableError(f"campus {campus_id} unreachable")

    client = peers.clients[campus_id]
    headers = service_headers(client, peers.sender)

    if method == "GET":
        return _peer_answer(client.get(path, headers=headers))

    return _peer_answer(client.post(path, json=payload or {}, headers=headers))


def _prepare_transfer(self, campus_id, transfer_id, payload):
    return _transfer_calls(
        self, campus_id, "POST", f"/api/campus/internal/transfers/{transfer_id}/prepare", payload
    )


def _commit_transfer(self, campus_id, transfer_id):
    return _transfer_calls(
        self, campus_id, "POST", f"/api/campus/internal/transfers/{transfer_id}/commit"
    )


def _rollback_transfer(self, campus_id, transfer_id):
    return _transfer_calls(
        self, campus_id, "POST", f"/api/campus/internal/transfers/{transfer_id}/rollback"
    )


def _transfer_status(self, campus_id, transfer_id):
    return _transfer_calls(
        self, campus_id, "GET", f"/api/campus/internal/transfers/{transfer_id}"
    )


InProcessPeers.prepare_transfer = _prepare_transfer
InProcessPeers.commit_transfer = _commit_transfer
InProcessPeers.rollback_transfer = _rollback_transfer
InProcessPeers.transfer_status = _transfer_status
