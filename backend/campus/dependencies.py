from collections.abc import Callable

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from library_backend.security.permissions import Permission, Role
from library_backend.security.token_dependencies import (
    TokenPrincipal,
    require_token_permission,
)

from backend.campus.config import CampusSettings


_bearer_scheme = HTTPBearer(auto_error=False)


def get_campus_settings_from_request(request: Request) -> CampusSettings:
    """Return the settings of the campus API handling this request."""
    return request.app.state.settings


def require_campus_staff(
    permission: Permission,
) -> Callable[..., TokenPrincipal]:
    """Require a permission and that the caller works at this campus.

    Admins may act at any campus. Everyone else (in practice librarians)
    must carry a ``campus`` claim equal to this API's ``CAMPUS_ID``.
    """
    permission_dependency = require_token_permission(permission)

    def campus_staff_dependency(
        principal: TokenPrincipal = Depends(permission_dependency),
        settings: CampusSettings = Depends(get_campus_settings_from_request),
    ) -> TokenPrincipal:
        if principal.role == Role.ADMIN:
            return principal

        if principal.campus != settings.campus_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This action is limited to staff of this campus.",
            )

        return principal

    return campus_staff_dependency


def get_bearer_token(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> str:
    """Return the caller's raw bearer token so it can be forwarded."""
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return credentials.credentials
