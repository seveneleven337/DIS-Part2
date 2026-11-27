from pydantic import SecretStr

from library_backend.config import Settings


def test_settings_use_default_values():
    settings = Settings()

    assert settings.service_name == "library-backend"
    assert settings.environment == "development"
    assert settings.log_level == "INFO"
    assert settings.database_url is None


def test_settings_load_values_from_environment(monkeypatch):
    monkeypatch.setenv("SERVICE_NAME", "users-api")
    monkeypatch.setenv("ENVIRONMENT", "testing")
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+psycopg://test:test@localhost/test_db",
    )

    settings = Settings()

    assert settings.service_name == "users-api"
    assert settings.environment == "testing"
    assert settings.log_level == "DEBUG"
    assert isinstance(settings.database_url, SecretStr)
    assert (
        settings.database_url_value
        == "postgresql+psycopg://test:test@localhost/test_db"
    )


def test_database_url_is_hidden_from_settings_representation():
    password = "sensitive-password"
    settings = Settings(
        database_url=f"postgresql+psycopg://user:{password}@localhost/db"
    )

    assert password not in repr(settings)
