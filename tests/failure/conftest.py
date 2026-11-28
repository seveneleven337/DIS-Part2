"""Helpers for the failure tests.

These run on the host (not in a container), because they stop and start
containers with the docker CLI. They talk to the stack through the gateway
on localhost:8080 and need nothing but the standard library and pytest.

    make test-failure      (or: python -m pytest tests/failure -v)

They are disruptive, so they are not part of `make test`. Every test puts
the containers it stopped back up again, even when it fails.
"""

import json
import os
import secrets
import subprocess
import time
import uuid
from contextlib import contextmanager
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import pytest


GATEWAY = os.environ.get("FAILURE_GATEWAY_URL", "http://127.0.0.1:8080")


def api(path, method="GET", payload=None, token=None, timeout=15):
    """Call the gateway. Returns (status, body, headers); status is None on timeout."""
    headers = {"Content-Type": "application/json"}

    if token:
        headers["Authorization"] = f"Bearer {token}"

    data = json.dumps(payload).encode() if payload is not None else None
    request = Request(f"{GATEWAY}{path}", data=data, headers=headers, method=method)

    try:
        with urlopen(request, timeout=timeout) as response:
            raw = response.read()
            return response.status, json.loads(raw) if raw else None, response.headers
    except HTTPError as error:
        raw = error.read()
        try:
            body = json.loads(raw)
        except ValueError:
            body = raw.decode(errors="replace")
        return error.code, body, error.headers
    except (TimeoutError, URLError):
        return None, None, {}


def docker(*args):
    return subprocess.run(["docker", *args], check=True, capture_output=True, text=True).stdout


def wait_until(check, timeout=60, interval=1.0, what="condition"):
    deadline = time.monotonic() + timeout

    while time.monotonic() < deadline:
        if check():
            return

        time.sleep(interval)

    raise AssertionError(f"Timed out waiting for {what}")


def wait_healthy(container, timeout=90):
    """Wait until a container's health check passes (or it has none and runs)."""

    def ready():
        state = docker(
            "inspect", "-f",
            "{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}",
            container,
        ).split()
        return state[0] == "running" and state[1] in ("healthy", "none")

    wait_until(ready, timeout=timeout, what=f"{container} to be healthy")


@contextmanager
def stopped(*containers):
    """Stop containers for the duration of the block, then start them and wait."""
    for container in containers:
        docker("stop", container)

    try:
        yield
    finally:
        for container in containers:
            docker("start", container)

        for container in containers:
            wait_healthy(container)


@pytest.fixture(scope="session")
def admin_token():
    """A fresh admin made with the create_admin command (no seed needed)."""
    email = f"failure-admin-{uuid.uuid4().hex[:8]}@example.com"
    password = secrets.token_urlsafe(16)
    docker(
        "exec", "-e", f"ADMIN_PASSWORD={password}", "library-users-api",
        "python", "-m", "backend.users.create_admin", email,
    )
    status, body, _ = api("/api/auth/login", "POST", {"email": email, "password": password})
    assert status == 200, body

    return body["access_token"]


@pytest.fixture(scope="session")
def make_user(admin_token):
    """make_user(role, campus) -> (user_id, token), created through the admin API."""

    def factory(role="student", campus=None):
        email = f"failure-{role}-{uuid.uuid4().hex[:8]}@example.com"
        password = secrets.token_urlsafe(16)
        payload = {"email": email, "password": password, "role": role}

        if campus:
            payload["campus_id"] = campus

        status, user, _ = api("/api/admin/users", "POST", payload, admin_token)
        assert status == 201, user
        status, login, _ = api("/api/auth/login", "POST", {"email": email, "password": password})
        assert status == 200, login

        return user["id"], login["access_token"]

    return factory


def new_copy(librarian_token, campus="a"):
    status, copy, _ = api(
        f"/api/campuses/{campus}/copies",
        "POST",
        {"catalogue_book_id": str(uuid.uuid4())},
        librarian_token,
    )
    assert status == 201, copy

    return copy


def borrow(librarian_token, barcode, user_id, campus="a"):
    return api(
        f"/api/campuses/{campus}/loans",
        "POST",
        {"barcode": barcode, "user_id": user_id},
        librarian_token,
    )
