from functools import lru_cache

from pydantic import SecretStr

from library_backend.config import Settings


class CatalogueSettings(Settings):
    """Configuration for the global catalogue API."""

    service_name: str = "catalogue-api"

    # Comma-separated URLs of the read-only streaming replicas. Reads are
    # spread over them; writes always go to DATABASE_URL (the primary).
    catalogue_read_database_urls: SecretStr | None = None

    @property
    def read_database_urls(self) -> list[str]:
        """CATALOGUE_READ_DATABASE_URLS split into a list."""
        if self.catalogue_read_database_urls is None:
            return []

        return [
            url.strip()
            for url in self.catalogue_read_database_urls.get_secret_value().split(",")
            if url.strip()
        ]


@lru_cache(maxsize=1)
def get_catalogue_settings() -> CatalogueSettings:
    """Catalogue settings from the environment (cached)."""
    return CatalogueSettings()
