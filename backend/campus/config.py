from functools import lru_cache

from library_backend.campuses import CampusId, is_valid_campus_id
from library_backend.config import Settings


__all__ = ["CampusId", "CampusSettings", "get_campus_settings"]


class CampusSettings(Settings):
    """Configuration for an individual campus API."""

    campus_id: CampusId = "A"
    service_name: str = "campus-api"

    users_api_url: str | None = None
    http_timeout_seconds: float = 3.0
    loan_period_days: int = 14

    # "B=http://campus-b-api:8000,C=http://campus-c-api:8000"
    peer_campus_urls: str = ""

    worker_poll_interval_seconds: float = 2.0
    worker_batch_size: int = 100
    retry_base_seconds: float = 2.0
    retry_max_seconds: float = 300.0

    # A transfer still undecided after this long is aborted by recovery, and
    # a destination asks the owner about a prepared half this old.
    transfer_timeout_seconds: float = 30.0

    @property
    def peer_urls(self) -> dict[str, str]:
        """Parse PEER_CAMPUS_URLS into {campus_id: base_url}."""
        urls: dict[str, str] = {}

        for entry in self.peer_campus_urls.split(","):
            entry = entry.strip()

            if not entry:
                continue

            campus, separator, url = entry.partition("=")
            campus = campus.strip().upper()
            url = url.strip().rstrip("/")

            if not separator or not url or not is_valid_campus_id(campus):
                raise ValueError(f"Invalid PEER_CAMPUS_URLS entry: {entry!r}")

            if campus == self.campus_id:
                raise ValueError("PEER_CAMPUS_URLS must not list this campus.")

            urls[campus] = url

        return urls


@lru_cache(maxsize=1)
def get_campus_settings() -> CampusSettings:
    """Return cached campus configuration."""
    return CampusSettings()
