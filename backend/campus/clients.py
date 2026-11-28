from typing import Any
from uuid import UUID

from fastapi import Request

from library_backend.security.service_tokens import create_service_token

from backend.campus.config import CampusSettings
from backend.campus.http_client import ServiceUnavailableError, send_json


class UsersApiUnavailableError(RuntimeError):
    """The Users API could not answer, so eligibility is unknown."""


class UserNotFoundError(LookupError):
    """The Users API does not know this user."""


class UsersApiRejectedError(PermissionError):
    """The Users API refused the forwarded credentials."""


class UsersClient:
    """Talks to the central Users API on behalf of the caller."""

    def __init__(self, base_url: str | None, timeout: float = 3.0) -> None:
        self._base_url = base_url.rstrip("/") if base_url else None
        self._timeout = timeout

    def is_active(self, user_id: UUID, bearer_token: str) -> bool:
        """Return whether a user may borrow, using the caller's own token."""
        if self._base_url is None:
            raise UsersApiUnavailableError("USERS_API_URL is not configured.")

        try:
            response = send_json(
                "GET",
                f"{self._base_url}/api/auth/users/{user_id}/eligibility",
                headers={"Authorization": f"Bearer {bearer_token}"},
                timeout=self._timeout,
            )
        except ServiceUnavailableError as exc:
            raise UsersApiUnavailableError(str(exc)) from None

        if response.status == 404:
            raise UserNotFoundError(str(user_id))

        if response.status in (401, 403):
            raise UsersApiRejectedError(
                "The Users API rejected the forwarded credentials."
            )

        if (
            response.status != 200
            or not isinstance(response.body, dict)
            or not isinstance(response.body.get("active"), bool)
        ):
            raise UsersApiUnavailableError(
                f"Unexpected Users API response: {response.status}."
            )

        return response.body["active"]


def get_users_client(request: Request) -> UsersClient:
    """FastAPI dependency; tests replace it via ``dependency_overrides``."""
    settings: CampusSettings = request.app.state.settings

    return UsersClient(
        settings.users_api_url,
        timeout=settings.http_timeout_seconds,
    )


class PeerUnavailableError(RuntimeError):
    """A peer campus did not accept the request; try again later."""


class PeerRejectedError(RuntimeError):
    """A peer refused the request for good; retrying will not help."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


# Answers to a forwarded return that mean "never going to work".
_RETURN_REJECTION_STATUSES = frozenset({404, 409, 422})


class PeerCampusClient:
    """Calls other campuses' internal endpoints with a service token."""

    def __init__(self, settings: CampusSettings) -> None:
        self._settings = settings
        self._urls = settings.peer_urls

    def _post(
        self,
        campus_id: str,
        path: str,
        payload: Any,
        rejection_statuses: frozenset[int] = frozenset(),
        method: str = "POST",
    ) -> Any:
        base_url = self._urls.get(campus_id)

        if base_url is None:
            raise PeerUnavailableError(f"No URL configured for campus {campus_id}.")

        token = create_service_token(self._settings.campus_id, self._settings)

        try:
            response = send_json(
                method,
                f"{base_url}{path}",
                payload=payload,
                headers={"Authorization": f"Bearer {token}"},
                timeout=self._settings.http_timeout_seconds,
            )
        except ServiceUnavailableError as exc:
            raise PeerUnavailableError(str(exc)) from None

        if response.status in rejection_statuses:
            detail = response.body.get("detail") if isinstance(
                response.body, dict
            ) else None
            raise PeerRejectedError(
                response.status,
                str(detail or f"Campus {campus_id} refused the request."),
            )

        if response.status != 200:
            raise PeerUnavailableError(
                f"Campus {campus_id} answered {response.status}: {response.body}"
            )

        return response.body

    def send_event(self, campus_id: str, payload: dict[str, Any]) -> None:
        """Deliver one outbox event to a peer campus. Raises PeerUnavailableError to retry."""
        self._post(campus_id, "/api/campus/internal/events", payload)

    def forward_return(self, campus_id: str, payload: dict[str, Any]) -> Any:
        """Report a hand-in to the owning campus. Returns its receipt; raises PeerRejectedError if refused for good."""
        return self._post(
            campus_id,
            "/api/campus/internal/returns",
            payload,
            rejection_statuses=_RETURN_REJECTION_STATUSES,
        )


    # --- 2PC copy transfers (see backend/campus/transfers.py) ---------------

    def prepare_transfer(
        self,
        campus_id: str,
        transfer_id: UUID,
        payload: dict[str, Any],
    ) -> Any:
        """Ask the destination to prepare its half. Its answer is the vote."""
        return self._post(
            campus_id,
            f"/api/campus/internal/transfers/{transfer_id}/prepare",
            payload,
            rejection_statuses=_TRANSFER_REJECTION_STATUSES,
        )

    def commit_transfer(self, campus_id: str, transfer_id: UUID) -> Any:
        """Tell the destination to commit its half of a transfer (idempotent)."""
        return self._post(
            campus_id,
            f"/api/campus/internal/transfers/{transfer_id}/commit",
            {},
            rejection_statuses=_TRANSFER_REJECTION_STATUSES,
        )

    def rollback_transfer(self, campus_id: str, transfer_id: UUID) -> Any:
        """Tell the destination to roll back its half of a transfer (idempotent)."""
        return self._post(
            campus_id,
            f"/api/campus/internal/transfers/{transfer_id}/rollback",
            {},
            rejection_statuses=_TRANSFER_REJECTION_STATUSES,
        )

    def transfer_status(self, campus_id: str, transfer_id: UUID) -> Any:
        """Ask the owner what it decided about a transfer."""
        return self._post(
            campus_id,
            f"/api/campus/internal/transfers/{transfer_id}",
            None,
            rejection_statuses=_TRANSFER_REJECTION_STATUSES,
            method="GET",
        )


_TRANSFER_REJECTION_STATUSES = frozenset({404, 409, 422})


def get_peer_client(request: Request) -> PeerCampusClient:
    """FastAPI dependency; tests replace it via ``dependency_overrides``."""
    return PeerCampusClient(request.app.state.settings)
