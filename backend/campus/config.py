from functools import lru_cache
from typing import Literal

from library_backend.config import Settings


CampusId = Literal["A", "B", "C"]


class CampusSettings(Settings):
    """Configuration for an individual campus API."""

    campus_id: CampusId = "A"
    service_name: str = "campus-api"


@lru_cache(maxsize=1)
def get_campus_settings() -> CampusSettings:
    """Return cached campus configuration."""
    return CampusSettings()
