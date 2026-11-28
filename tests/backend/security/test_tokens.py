from datetime import timedelta

import jwt
import pytest
from jwt import ExpiredSignatureError, InvalidTokenError

from library_backend.config import Settings
from library_backend.security.tokens import (
    TokenConfigurationError,
    create_access_token,
    decode_access_token,
)


@pytest.fixture
def settings():
    return Settings(
        jwt_secret_key="test-only-secret-key-with-sufficient-length",
        jwt_algorithm="HS256",
        access_token_expire_minutes=30,
    )


def test_access_token_contains_expected_claims(settings):
    token = create_access_token(
        subject="user-123",
        role="student",
        settings=settings,
    )

    payload = decode_access_token(token, settings)

    assert payload["sub"] == "user-123"
    assert payload["role"] == "student"
    assert payload["type"] == "access"
    assert "iat" in payload
    assert "exp" in payload


def test_token_cannot_be_verified_with_another_secret(settings):
    token = create_access_token(
        subject="user-123",
        role="student",
        settings=settings,
    )
    other_settings = Settings(
        jwt_secret_key="a-different-test-secret",
    )

    with pytest.raises(InvalidTokenError):
        decode_access_token(token, other_settings)


def test_expired_token_is_rejected(settings):
    token = create_access_token(
        subject="user-123",
        role="student",
        settings=settings,
        expires_delta=timedelta(seconds=-1),
    )

    with pytest.raises(ExpiredSignatureError):
        decode_access_token(token, settings)


def test_missing_jwt_secret_is_rejected():
    settings = Settings()

    with pytest.raises(TokenConfigurationError):
        create_access_token(
            subject="user-123",
            role="student",
            settings=settings,
        )


def test_empty_subject_is_rejected(settings):
    with pytest.raises(ValueError):
        create_access_token(
            subject="",
            role="student",
            settings=settings,
        )


def test_empty_role_is_rejected(settings):
    with pytest.raises(ValueError):
        create_access_token(
            subject="user-123",
            role="",
            settings=settings,
        )


def test_unsupported_algorithm_is_rejected():
    settings = Settings(
        jwt_secret_key="test-secret",
        jwt_algorithm="none",
    )

    with pytest.raises(TokenConfigurationError):
        create_access_token(
            subject="user-123",
            role="student",
            settings=settings,
        )


def test_token_with_wrong_type_is_rejected(settings):
    token = jwt.encode(
        {
            "sub": "user-123",
            "role": "student",
            "type": "refresh",
            "iat": 1_700_000_000,
            "exp": 1_900_000_000,
        },
        settings.jwt_secret_key_value,
        algorithm="HS256",
    )

    with pytest.raises(InvalidTokenError):
        decode_access_token(token, settings)


def test_token_without_campus_has_no_campus_claim(settings):
    token = create_access_token(
        subject="user-123",
        role="student",
        settings=settings,
    )

    payload = decode_access_token(token, settings)

    assert "campus" not in payload


def test_token_with_campus_contains_campus_claim(settings):
    token = create_access_token(
        subject="user-123",
        role="librarian",
        settings=settings,
        campus="B",
    )

    payload = decode_access_token(token, settings)

    assert payload["campus"] == "B"


def test_invalid_campus_is_rejected_when_creating_token(settings):
    with pytest.raises(ValueError):
        create_access_token(
            subject="user-123",
            role="librarian",
            settings=settings,
            campus="D",
        )


def test_token_with_invalid_campus_claim_is_rejected(settings):
    token = jwt.encode(
        {
            "sub": "user-123",
            "role": "librarian",
            "type": "access",
            "campus": "Z",
            "iat": 1_700_000_000,
            "exp": 1_900_000_000,
        },
        settings.jwt_secret_key_value,
        algorithm="HS256",
    )

    with pytest.raises(InvalidTokenError):
        decode_access_token(token, settings)
