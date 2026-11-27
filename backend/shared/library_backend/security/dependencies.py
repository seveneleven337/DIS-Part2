from collections.abc import Callable
from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError
from sqlalchemy.orm import Session

from library_backend.database import get_db_session
from library_backend.security.permissions import Permission, has_permission
from library_backend.security.tokens import (
    TokenConfigurationError,
    decode_access_token,
)
from library_backend.users.models import User


_bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    session: Session = Depends(get_db_session),
) -> User:
    """Resolve the authenticated user from a valid bearer token."""
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if credentials is None:
        raise unauthorized

    try:
        payload = decode_access_token(
            credentials.credentials,
            request.app.state.settings,
        )
        user_id = UUID(payload["sub"])
    except (InvalidTokenError, TokenConfigurationError, ValueError):
        raise unauthorized from None

    user = session.get(User, user_id)

    if user is None or not user.is_active:
        raise unauthorized

    return user


def require_permission(
    permission: Permission,
) -> Callable[..., User]:
    """Build a dependency that requires a specific user permission."""

    def permission_dependency(
        user: User = Depends(get_current_user),
    ) -> User:
        if not has_permission(user.role, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions.",
            )

        return user

    return permission_dependency
