from collections.abc import Callable, Iterator

import pytest
from fastapi.testclient import TestClient

from campus_helpers import build_campus_client


@pytest.fixture
def campus_client_factory() -> Iterator[Callable[..., TestClient]]:
    clients: list[TestClient] = []

    def factory(campus_id: str = "A", **settings_overrides) -> TestClient:
        client = build_campus_client(campus_id, **settings_overrides)
        clients.append(client)
        return client

    yield factory

    for client in clients:
        client.close()
        client.app.state.engine.dispose()


@pytest.fixture
def campus_client(campus_client_factory) -> TestClient:
    return campus_client_factory("A")
