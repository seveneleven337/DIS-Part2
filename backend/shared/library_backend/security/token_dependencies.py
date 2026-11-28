from collections.abc import Callable
from dataclasses import dataclass
from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError

from library_backend.security.permissions import Permission, has_permission
from library_backend.security.tokens import (
    TokenConfigurationError,
    decode_access_token,
)


_bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class TokenPrincipal:
    """Authenticated identity extracted from a validated access token."""

    user_id: UUID
    role: str
    campus: str | None = None


def get_token_principal(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> TokenPrincipal:
    """Validate a JWT without querying the Users database."""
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
        role = payload["role"]
        campus = payload.get("campus")

    except (InvalidTokenError, TokenConfigurationError, ValueError):
        raise unauthorized from None

    return TokenPrincipal(user_id=user_id, role=role, campus=campus)


def require_token_permission(
    permission: Permission,
) -> Callable[..., TokenPrincipal]:
    """Require a permission based on the role in a validated JWT."""

    def permission_dependency(
        principal: TokenPrincipal = Depends(get_token_principal),
    ) -> TokenPrincipal:
        if not has_permission(principal.role, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions.",
            )

        return principal

    return permission_dependency
