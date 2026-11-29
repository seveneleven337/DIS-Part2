from urllib.error import HTTPError
from urllib.request import urlopen

import pytest

from conftest import gateway_url


BACKEND_ROUTES = [
    ("/", 502),
    ("/api/auth/health", 200),
    ("/api/admin/health", 401),
    ("/api/catalogue/health", 200),
    ("/api/campuses/a/info", 200),
    ("/api/campuses/b/info", 200),
    ("/api/campuses/c/info", 200),
    ("/api/campuses/a/internal/events", 404),
    ("/api/campuses/b/internal/returns", 404),
]


@pytest.mark.parametrize(("path", "expected_status"), BACKEND_ROUTES)
def test_backend_route_reaches_expected_service(path, expected_status):
    try:
        with urlopen(gateway_url(path), timeout=10) as response:
            status = response.status
    except HTTPError as error:
        status = error.code

    assert status == expected_status, (
        f"Expected HTTP {expected_status} for {path}; "
        f"received HTTP {status}"
    )
