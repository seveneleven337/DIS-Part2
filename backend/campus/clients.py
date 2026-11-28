from uuid import UUID

from fastapi import Request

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
