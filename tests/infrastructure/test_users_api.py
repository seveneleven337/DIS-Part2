import json
import uuid
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from conftest import connect_database, gateway_url


def api_request(path, method="GET", payload=None, token=None):
    headers = {}

    data = None

    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"

    if token is not None:
        headers["Authorization"] = f"Bearer {token}"

    request = Request(
        gateway_url(path),
        data=data,
        headers=headers,
        method=method,
    )

    try:
        with urlopen(request, timeout=15) as response:
            return response.status, json.loads(response.read())
    except HTTPError as error:
        body = error.read().decode("utf-8")

        try:
            parsed_body = json.loads(body)
        except json.JSONDecodeError:
            parsed_body = {"detail": body}

        return error.code, parsed_body


def test_users_api_registration_login_and_database_persistence():
    email = f"integration-{uuid.uuid4().hex}@example.com"
    password = "correct-horse-battery-staple"

    register_status, registered_user = api_request(
        "/api/auth/register",
        method="POST",
        payload={
            "email": email,
            "password": password,
        },
    )

    assert register_status == 201
    assert registered_user["email"] == email
    assert registered_user["role"] == "student"
    assert "password_hash" not in registered_user

    login_status, login_result = api_request(
        "/api/auth/login",
        method="POST",
        payload={
            "email": email,
            "password": password,
        },
    )

    assert login_status == 200
    assert login_result["token_type"] == "bearer"

    token = login_result["access_token"]

    me_status, current_user = api_request(
        "/api/auth/me",
        token=token,
    )

    assert me_status == 200
    assert current_user["id"] == registered_user["id"]
    assert current_user["email"] == email

    with connect_database(
        "USERS",
        "users-db-primary",
    ) as connection:
        persisted_user = connection.execute(
            """
            SELECT email, role
            FROM users
            WHERE id = %s
            """,
            (registered_user["id"],),
        ).fetchone()

    assert persisted_user is not None
    assert persisted_user[0] == email
    assert persisted_user[1] == "student"


def test_users_api_rejects_duplicate_registration():
    email = f"duplicate-{uuid.uuid4().hex}@example.com"
    payload = {
        "email": email,
        "password": "correct-horse-battery-staple",
    }

    first_status, _ = api_request(
        "/api/auth/register",
        method="POST",
        payload=payload,
    )

    second_status, _ = api_request(
        "/api/auth/register",
        method="POST",
        payload=payload,
    )

    assert first_status == 201
    assert second_status == 409


def test_users_api_rejects_invalid_login():
    status, _ = api_request(
        "/api/auth/login",
        method="POST",
        payload={
            "email": f"unknown-{uuid.uuid4().hex}@example.com",
            "password": "incorrect-password",
        },
    )

    assert status == 401


def test_users_api_me_requires_authentication():
    status, _ = api_request("/api/auth/me")

    assert status == 401


def test_admin_endpoint_rejects_student():
    email = f"student-{uuid.uuid4().hex}@example.com"
    password = "correct-horse-battery-staple"

    register_status, _ = api_request(
        "/api/auth/register",
        method="POST",
        payload={
            "email": email,
            "password": password,
        },
    )

    assert register_status == 201

    login_status, login_result = api_request(
        "/api/auth/login",
        method="POST",
        payload={
            "email": email,
            "password": password,
        },
    )

    assert login_status == 200

    status, _ = api_request(
        "/api/admin/health",
        token=login_result["access_token"],
    )

    assert status == 403
