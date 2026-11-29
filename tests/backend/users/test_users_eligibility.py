from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from backend.users.main import create_users_app
from library_backend.config import Settings
from library_backend.security.tokens import create_access_token
from library_backend.users.models import Base, User


@pytest.fixture
def client():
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
    )

    test_client = TestClient(create_users_app(settings=settings, engine=engine))

    try:
        yield test_client
    finally:
        test_client.close()
        engine.dispose()


def add_user(client, email, role="student", campus_id=None, is_active=True):
    with client.app.state.session_factory() as session:
        user = User(
            email=email,
            password_hash="not-a-real-hash",
            role=role,
            campus_id=campus_id,
            is_active=is_active,
        )
        session.add(user)
        session.commit()
        session.refresh(user)

        return user


def bearer(client, user):
    token = create_access_token(
        subject=str(user.id),
        role=user.role,
        settings=client.app.state.settings,
        campus=user.campus_id,
    )

    return {"Authorization": f"Bearer {token}"}


@pytest.mark.parametrize("is_active", [True, False])
def test_librarian_can_check_eligibility(client, is_active):
    librarian = add_user(client, "lib@example.com", "librarian", "A")
    student = add_user(client, "s@example.com", is_active=is_active)

    response = client.get(
        f"/api/auth/users/{student.id}/eligibility",
        headers=bearer(client, librarian),
    )

    assert response.status_code == 200
    assert response.json() == {
        "user_id": str(student.id),
        "active": is_active,
    }


def test_admin_can_check_eligibility(client):
    admin = add_user(client, "admin@example.com", "admin")
    student = add_user(client, "s@example.com")

    response = client.get(
        f"/api/auth/users/{student.id}/eligibility",
        headers=bearer(client, admin),
    )

    assert response.status_code == 200
    assert response.json()["active"] is True


def test_student_cannot_check_eligibility(client):
    student = add_user(client, "s@example.com")

    response = client.get(
        f"/api/auth/users/{student.id}/eligibility",
        headers=bearer(client, student),
    )

    assert response.status_code == 403


def test_eligibility_requires_authentication(client):
    response = client.get(f"/api/auth/users/{uuid4()}/eligibility")

    assert response.status_code == 401


def test_eligibility_of_unknown_user_is_404(client):
    librarian = add_user(client, "lib@example.com", "librarian", "B")

    response = client.get(
        f"/api/auth/users/{uuid4()}/eligibility",
        headers=bearer(client, librarian),
    )

    assert response.status_code == 404


def test_eligibility_does_not_expose_personal_data(client):
    librarian = add_user(client, "lib@example.com", "librarian", "C")
    student = add_user(client, "s@example.com")

    body = client.get(
        f"/api/auth/users/{student.id}/eligibility",
        headers=bearer(client, librarian),
    ).json()

    assert set(body) == {"user_id", "active"}
