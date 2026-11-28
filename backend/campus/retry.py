from datetime import timedelta

from backend.campus.config import CampusSettings


def backoff_delay(attempts: int, settings: CampusSettings) -> timedelta:
    """Exponential backoff: base, 2*base, 4*base, ... capped at max."""
    exponent = max(attempts - 1, 0)
    seconds = min(
        settings.retry_base_seconds * (2 ** min(exponent, 30)),
        settings.retry_max_seconds,
    )

    return timedelta(seconds=seconds)
