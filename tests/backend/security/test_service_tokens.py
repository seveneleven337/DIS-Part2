from datetime import timedelta
from uuid import UUID

import pytest

from library_backend.config import Settings
from library_backend.security.service_tokens import (
    SERVICE_TOKEN_TTL,
    create_service_token,
    service_subject,
)
from library_backend.security.tokens import decode_access_token


@pytest.fixture
def settings():
    return Settings(jwt_secret_key="test-only-secret-key-with-sufficient-length")


def test_service_token_claims(settings):
    payload = decode_access_token(create_service_token("B", settings), settings)

    assert payload["role"] == "service"
    assert payload["campus"] == "B"
    assert UUID(payload["sub"]) == service_subject("B")
    assert payload["exp"] - payload["iat"] == SERVICE_TOKEN_TTL.total_seconds()


def test_service_token_is_short_lived():
    assert SERVICE_TOKEN_TTL <= timedelta(minutes=5)


def test_service_subjects_are_stable_and_distinct():
    assert service_subject("A") == service_subject("A")
    assert len({service_subject(c) for c in "ABC"}) == 3


def test_service_token_requires_valid_campus(settings):
    with pytest.raises(ValueError):
        create_service_token("Z", settings)
