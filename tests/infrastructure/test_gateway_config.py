from urllib.request import urlopen

from conftest import gateway_url


def test_gateway_health_endpoint():
    with urlopen(gateway_url("/health"), timeout=5) as response:
        body = response.read().decode("utf-8")

    assert response.status == 200
    assert body.strip() == "healthy"
