from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        case_sensitive=False,
        extra="ignore",
        env_file=None,
    )

    service_name: str = "library-backend"
    environment: str = "development"
    log_level: str = "INFO"
    database_url: SecretStr | None = None

    jwt_secret_key: SecretStr | None = None
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30

    @property
    def database_url_value(self) -> str | None:
        """Return the database URL without exposing it in settings repr."""
        if self.database_url is None:
            return None

        return self.database_url.get_secret_value()

    @property
    def jwt_secret_key_value(self) -> str | None:
        """Return the JWT signing key without exposing it in settings repr."""
        if self.jwt_secret_key is None:
            return None

        return self.jwt_secret_key.get_secret_value()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
