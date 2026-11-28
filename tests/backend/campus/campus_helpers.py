"""Shared helpers for campus API tests."""

from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from backend.campus.config import CampusSettings
from backend.campus.main import create_campus_app
from backend.campus.models import CampusBase, CopyStatus, PhysicalCopy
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
