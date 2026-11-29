from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from backend.users.main import create_users_app
from library_backend.config import Settings
from library_backend.security.tokens import decode_access_token
from library_backend.users.models import Base, User


def create_test_client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(bind=engine)

    settings = Settings(
        service_name="users-api-test",
        jwt_secret_key=SecretStr(
            "test-signing-secret-key-with-at-least-32-bytes"
        ),
        access_token_expire_minutes=30,
    )

    app = create_users_app(settings=settings, engine=engine)
    client = TestClient(app)
    return client, engine


def register_user(client: TestClient, email="student@example.com"):
    return client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": "correct-horse-battery-staple",
        },
    )


def test_auth_health_endpoint():
    client, engine = create_test_client()

    try:
        response = client.get("/api/auth/health")

        assert response.status_code == 200
        assert response.json()["service"] == "users-api"
    finally:
        client.close()
        engine.dispose()


def test_register_creates_student_and_normalizes_email():
    client, engine = create_test_client()

    try:
        response = register_user(client, "  STUDENT@EXAMPLE.COM ")

        assert response.status_code == 201
        body = response.json()

        assert body["email"] == "student@example.com"
        assert body["role"] == "student"
        assert body["is_active"] is True
        assert body["campus_id"] is None
        assert "password_hash" not in body
        assert "password" not in body
    finally:
        client.close()
        engine.dispose()


def test_register_rejects_duplicate_email():
    client, engine = create_test_client()

    try:
        first = register_user(client)
        second = register_user(client)

        assert first.status_code == 201
        assert second.status_code == 409
    finally:
        client.close()
        engine.dispose()


def test_register_rejects_client_supplied_role():
    client, engine = create_test_client()

    try:
        response = client.post(
            "/api/auth/register",
            json={
                "email": "student@example.com",
                "password": "correct-horse-battery-staple",
                "role": "admin",
            },
        )

        assert response.status_code == 422
    finally:
        client.close()
        engine.dispose()


def test_register_rejects_short_password():
    client, engine = create_test_client()

    try:
        response = client.post(
            "/api/auth/register",
            json={
                "email": "student@example.com",
                "password": "short",
            },
        )

        assert response.status_code == 422
    finally:
        client.close()
        engine.dispose()


def test_register_rejects_invalid_email():
    client, engine = create_test_client()

    try:
        response = client.post(
            "/api/auth/register",
            json={
                "email": "not-an-email",
                "password": "correct-horse-battery-staple",
            },
        )

        assert response.status_code == 422
    finally:
        client.close()
        engine.dispose()


def test_login_returns_access_token():
    client, engine = create_test_client()

    try:
        registration = register_user(client)
        assert registration.status_code == 201

        response = client.post(
            "/api/auth/login",
            json={
                "email": "STUDENT@EXAMPLE.COM",
                "password": "correct-horse-battery-staple",
            },
        )

        assert response.status_code == 200
        body = response.json()

        assert body["token_type"] == "bearer"
        assert body["access_token"]
        assert body["user"]["email"] == "student@example.com"
        assert "password_hash" not in body["user"]
    finally:
        client.close()
        engine.dispose()


def test_login_rejects_invalid_password():
    client, engine = create_test_client()

    try:
        register_user(client)

        response = client.post(
            "/api/auth/login",
            json={
                "email": "student@example.com",
                "password": "incorrect-password",
            },
        )

        assert response.status_code == 401
    finally:
        client.close()
        engine.dispose()


def test_me_requires_authentication():
    client, engine = create_test_client()

    try:
        response = client.get("/api/auth/me")

        assert response.status_code == 401
    finally:
        client.close()
        engine.dispose()


def test_me_returns_authenticated_user():
    client, engine = create_test_client()

    try:
        register_user(client)

        login_response = client.post(
            "/api/auth/login",
            json={
                "email": "student@example.com",
                "password": "correct-horse-battery-staple",
            },
        )

        token = login_response.json()["access_token"]

        response = client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        assert response.json()["email"] == "student@example.com"
        assert response.json()["role"] == "student"
    finally:
        client.close()
        engine.dispose()


def test_me_rejects_invalid_token():
    client, engine = create_test_client()

    try:
        response = client.get(
            "/api/auth/me",
            headers={"Authorization": "Bearer invalid.token.value"},
        )

        assert response.status_code == 401
    finally:
        client.close()
        engine.dispose()


def test_inactive_user_cannot_authenticate():
    client, engine = create_test_client()

    try:
        register_user(client)

        with client.app.state.session_factory() as session:
            user = session.query(User).filter_by(
                email="student@example.com"
            ).one()
            user.is_active = False
            session.commit()

        login_response = client.post(
            "/api/auth/login",
            json={
                "email": "student@example.com",
                "password": "correct-horse-battery-staple",
            },
        )

        assert login_response.status_code == 401
    finally:
        client.close()
        engine.dispose()


def test_register_accepts_optional_campus():
    client, engine = create_test_client()

    try:
        response = client.post(
            "/api/auth/register",
            json={
                "email": "student@example.com",
                "password": "correct-horse-battery-staple",
                "campus_id": "B",
            },
        )

        assert response.status_code == 201
        assert response.json()["campus_id"] == "B"
    finally:
        client.close()
        engine.dispose()


def test_register_rejects_unknown_campus():
    client, engine = create_test_client()

    try:
        response = client.post(
            "/api/auth/register",
            json={
                "email": "student@example.com",
                "password": "correct-horse-battery-staple",
                "campus_id": "D",
            },
        )

        assert response.status_code == 422
    finally:
        client.close()
        engine.dispose()


def test_login_token_has_no_campus_claim_without_campus():
    client, engine = create_test_client()

    try:
        register_user(client)

        response = client.post(
            "/api/auth/login",
            json={
                "email": "student@example.com",
                "password": "correct-horse-battery-staple",
            },
        )

        payload = decode_access_token(
            response.json()["access_token"],
            client.app.state.settings,
        )

        assert "campus" not in payload
        assert response.json()["user"]["campus_id"] is None
    finally:
        client.close()
        engine.dispose()


def test_librarian_login_token_contains_campus_claim():
    client, engine = create_test_client()

    try:
        register_user(client, "librarian@example.com")

        with client.app.state.session_factory() as session:
            user = session.query(User).filter_by(
                email="librarian@example.com"
            ).one()
            user.role = "librarian"
            user.campus_id = "A"
            session.commit()

        response = client.post(
            "/api/auth/login",
            json={
                "email": "librarian@example.com",
                "password": "correct-horse-battery-staple",
            },
        )

        assert response.status_code == 200
        body = response.json()
        payload = decode_access_token(
            body["access_token"],
            client.app.state.settings,
        )

        assert payload["role"] == "librarian"
        assert payload["campus"] == "A"
        assert body["user"]["campus_id"] == "A"

        me_response = client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {body['access_token']}"},
        )

        assert me_response.status_code == 200
        assert me_response.json()["campus_id"] == "A"
    finally:
        client.close()
        engine.dispose()
