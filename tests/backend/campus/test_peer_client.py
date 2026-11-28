"""Tests for the real PeerCampusClient against a throwaway HTTP server."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from pydantic import SecretStr

from backend.campus.clients import PeerCampusClient, PeerUnavailableError
from backend.campus.config import CampusSettings
from library_backend.security.tokens import decode_access_token
from campus_helpers import TEST_JWT_SECRET


class StubPeer:
    def __init__(self):
        self.status = 200
        self.requests: list[tuple[str, str | None, object]] = []
        stub = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):  # noqa: N802
                length = int(self.headers.get("Content-Length", 0))
                body = json.loads(self.rfile.read(length))
                stub.requests.append(
                    (self.path, self.headers.get("Authorization"), body)
                )
                raw = json.dumps({"result": "applied"}).encode()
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
    with StubPeer() as server:
        yield server


def settings_for(peer_url: str) -> CampusSettings:
    return CampusSettings(
        campus_id="A",
        jwt_secret_key=SecretStr(TEST_JWT_SECRET),
        peer_campus_urls=f"B={peer_url}",
        http_timeout_seconds=1,
    )


def test_send_event_posts_payload_with_service_token(stub):
    settings = settings_for(stub.url)

    PeerCampusClient(settings).send_event("B", {"event_id": "x"})

    [(path, authorization, body)] = stub.requests
    assert path == "/api/campus/internal/events"
    assert body == {"event_id": "x"}

    claims = decode_access_token(authorization.removeprefix("Bearer "), settings)
    assert claims["role"] == "service"
    assert claims["campus"] == "A"


@pytest.mark.parametrize("status_code", [403, 422, 500, 503])
def test_non_200_is_unavailable(stub, status_code):
    stub.status = status_code

    with pytest.raises(PeerUnavailableError):
        PeerCampusClient(settings_for(stub.url)).send_event("B", {})


def test_unconfigured_peer_is_unavailable(stub):
    with pytest.raises(PeerUnavailableError):
        PeerCampusClient(settings_for(stub.url)).send_event("C", {})
