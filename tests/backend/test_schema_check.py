"""Services refuse to start on a database left over from an older version."""

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine, text
from sqlalchemy.pool import StaticPool

from backend.users.main import create_users_app
from library_backend.config import Settings
from library_backend.database import StaleSchemaError, check_schema
from library_backend.users.models import Base


def engine_with_old_users_table():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    with engine.begin() as connection:
        # The users table as it was before campus_id was added.
        connection.execute(
            text(
                "CREATE TABLE users (id CHAR(32) PRIMARY KEY, email VARCHAR(320), "
                "password_hash VARCHAR(255), role VARCHAR(32), is_active BOOLEAN, "
                "created_at DATETIME)"
            )
        )

    return engine


def test_missing_column_is_reported_with_the_fix():
    engine = engine_with_old_users_table()

    with pytest.raises(StaleSchemaError) as caught:
        check_schema(engine, Base.metadata)

    assert "users.campus_id" in str(caught.value)
    assert "docker compose down -v" in str(caught.value)


def test_current_schema_passes():
    engine = create_engine("sqlite://", poolclass=StaticPool)
    Base.metadata.create_all(engine)

    check_schema(engine, Base.metadata)


def test_users_api_does_not_start_on_an_old_database():
    settings = Settings(
        service_name="users-api-test",
        jwt_secret_key=SecretStr("test-signing-secret-key-with-at-least-32-bytes"),
    )
    app = create_users_app(settings=settings, engine=engine_with_old_users_table())

    with pytest.raises(StaleSchemaError):
        with TestClient(app):
            pass
