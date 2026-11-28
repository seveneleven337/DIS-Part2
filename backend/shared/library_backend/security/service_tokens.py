"""Short-lived tokens for calls between campus services.

They are ordinary access tokens signed with the shared JWT secret, with
role ``service`` and the calling campus in the ``campus`` claim, so the
existing token dependencies validate them without a new secret.
"""

from datetime import timedelta
from uuid import NAMESPACE_URL, UUID, uuid5

from library_backend.campuses import is_valid_campus_id
from library_backend.config import Settings
from library_backend.security.permissions import Role
from library_backend.security.tokens import create_access_token


SERVICE_TOKEN_TTL = timedelta(seconds=60)


def service_subject(campus_id: str) -> UUID:
    """A stable, non-user UUID identifying a campus service."""
    return uuid5(NAMESPACE_URL, f"urn:library:campus-service:{campus_id}")


def create_service_token(
    campus_id: str,
    settings: Settings,
    ttl: timedelta = SERVICE_TOKEN_TTL,
) -> str:
    """Signed 60-second token for calls from campus_id's services to other campuses."""
    if not is_valid_campus_id(campus_id):
        raise ValueError("Service tokens need a valid campus id.")

    return create_access_token(
        subject=str(service_subject(campus_id)),
        role=Role.SERVICE.value,
        settings=settings,
        expires_delta=ttl,
        campus=campus_id,
    )
