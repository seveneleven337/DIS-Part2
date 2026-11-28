from functools import lru_cache

from library_backend.campuses import CampusId
from library_backend.config import Settings


__all__ = ["CampusId", "CampusSettings", "get_campus_settings"]


class CampusSettings(Settings):
    """Configuration for an individual campus API."""

    campus_id: CampusId = "A"
    service_name: str = "campus-api"

    users_api_url: str | None = None
    http_timeout_seconds: float = 3.0
    loan_period_days: int = 14


@lru_cache(maxsize=1)
def get_campus_settings() -> CampusSettings:
    """Return cached campus configuration."""
    return CampusSettings()
