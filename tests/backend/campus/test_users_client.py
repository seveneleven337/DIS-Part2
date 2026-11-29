"""Tests for the real UsersClient against a throwaway local HTTP server."""

import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from uuid import uuid4

import pytest

from backend.campus.clients import (
    UserNotFoundError,
    UsersApiRejectedError,
    UsersApiUnavailableError,
    UsersClient,
)


class StubUsersApi:
    def __init__(self):
        self.status = 200
        self.body: object = {"active": True}
        self.requests: list[tuple[str, str | None]] = []

        stub = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                stub.requests.append(
                    (self.path, self.headers.get("Authorization"))
                )
                raw = json.dumps(stub.body).encode()
                self.send_response(stub.status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def log_message(self, *_args):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        self.thread = threading.Thread(
            target=self.server.serve_forever,
            kwargs={"poll_interval": 0.01},
            daemon=True,
        )

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *_exc):
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture
def stub():
    with StubUsersApi() as server:
        yield server


@pytest.mark.parametrize("active", [True, False])
def test_returns_active_flag_and_forwards_token(stub, active):
    stub.body = {"user_id": "x", "active": active}
    user_id = uuid4()

    result = UsersClient(stub.url).is_active(user_id, "librarian-token")

    assert result is active
    assert stub.requests == [
        (
            f"/api/auth/users/{user_id}/eligibility",
            "Bearer librarian-token",
        )
    ]


def test_404_means_unknown_user(stub):
    stub.status = 404
    stub.body = {"detail": "User not found."}

    with pytest.raises(UserNotFoundError):
        UsersClient(stub.url).is_active(uuid4(), "t")


@pytest.mark.parametrize("status_code", [401, 403])
def test_auth_failures_are_rejections(stub, status_code):
    stub.status = status_code
    stub.body = {"detail": "no"}

    with pytest.raises(UsersApiRejectedError):
        UsersClient(stub.url).is_active(uuid4(), "t")


@pytest.mark.parametrize("status_code", [500, 502, 503])
def test_server_errors_mean_unavailable(stub, status_code):
    stub.status = status_code

    with pytest.raises(UsersApiUnavailableError):
        UsersClient(stub.url).is_active(uuid4(), "t")


def test_malformed_body_means_unavailable(stub):
    stub.body = {"unexpected": "shape"}

    with pytest.raises(UsersApiUnavailableError):
        UsersClient(stub.url).is_active(uuid4(), "t")


def test_unreachable_api_means_unavailable():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]

    client = UsersClient(f"http://127.0.0.1:{port}", timeout=0.2)

    with pytest.raises(UsersApiUnavailableError):
        client.is_active(uuid4(), "t")


def test_missing_url_means_unavailable():
    with pytest.raises(UsersApiUnavailableError):
        UsersClient(None).is_active(uuid4(), "t")
