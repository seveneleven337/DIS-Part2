from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from jwt import InvalidTokenError

from library_backend.config import Settings


class TokenConfigurationError(RuntimeError):
    """Raised when JWT settings are missing or invalid."""


def _get_signing_key(settings: Settings) -> str:
    secret = settings.jwt_secret_key_value

    if not secret:
        raise TokenConfigurationError(
            "JWT_SECRET_KEY must be configured."
        )

    if settings.jwt_algorithm != "HS256":
        raise TokenConfigurationError(
            "Only the HS256 JWT algorithm is supported."
        )

    return secret


def create_access_token(
    subject: str,
    role: str,
    settings: Settings,
    expires_delta: timedelta | None = None,
) -> str:
    """Create a signed JWT access token."""
    if not subject:
        raise ValueError("Token subject cannot be empty.")

    if not role:
        raise ValueError("Token role cannot be empty.")

    signing_key = _get_signing_key(settings)
    now = datetime.now(timezone.utc)
    expires_at = now + (
        expires_delta
        if expires_delta is not None
        else timedelta(minutes=settings.access_token_expire_minutes)
    )

    payload: dict[str, Any] = {
        "sub": subject,
        "role": role,
        "type": "access",
        "iat": now,
        "exp": expires_at,
    }

    return jwt.encode(
        payload,
        signing_key,
        algorithm=settings.jwt_algorithm,
    )


def decode_access_token(
    token: str,
    settings: Settings,
) -> dict[str, Any]:
    """Decode and validate a JWT access token."""
    signing_key = _get_signing_key(settings)

    try:
        payload = jwt.decode(
            token,
            signing_key,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "role", "type", "exp", "iat"]},
        )
    except InvalidTokenError:
        raise

    if payload.get("type") != "access":
        raise InvalidTokenError("Invalid token type.")

    if not isinstance(payload.get("sub"), str) or not payload["sub"]:
        raise InvalidTokenError("Invalid token subject.")

    if not isinstance(payload.get("role"), str) or not payload["role"]:
        raise InvalidTokenError("Invalid token role.")

    return payload
