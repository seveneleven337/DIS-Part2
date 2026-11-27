from urllib.error import HTTPError
from urllib.request import urlopen

import pytest

from conftest import gateway_url


BACKEND_ROUTES = [
    "/",
    "/api/auth/health",
    "/api/admin/health",
    "/api/catalogue/health",
    "/api/campuses/a/health",
    "/api/campuses/b/health",
    "/api/campuses/c/health",
]


@pytest.mark.parametrize("path", BACKEND_ROUTES)
def test_backend_route_reaches_unavailable_upstream(path):
    # Backend services are intentionally not implemented yet.
    # A 502 confirms that Nginx matched the route but cannot
    # contact the not-yet-existing upstream service.
    try:
        with urlopen(gateway_url(path), timeout=10) as response:
            status = response.status
    except HTTPError as error:
        status = error.code

    assert status == 502, (
        f"Expected HTTP 502 for {path} while its backend is absent; "
        f"received HTTP {status}"
    )
