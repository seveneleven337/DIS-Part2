import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.users.create_admin import create_or_promote_admin
from backend.users.main import create_users_app
from library_backend.config import Settings
from library_backend.security.passwords import hash_password, verify_password
from library_backend.security.tokens import create_access_token
from library_backend.users.models import Base, User


PASSWORD = "correct-horse-battery-staple"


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
        jwt_secret_key=SecretStr("test-signing-secret-key-with-at-least-32-bytes"),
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
            password_hash=hash_password(PASSWORD),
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


@pytest.fixture
def admin(client):
    return add_user(client, "admin@example.com", "admin")


def create(client, admin, **fields):
    payload = {"email": "new@example.com", "password": PASSWORD, **fields}

    return client.post("/api/admin/users", json=payload, headers=bearer(client, admin))


def test_admin_creates_librarian_who_can_log_in(client, admin):
    response = create(client, admin, role="librarian", campus_id="B")

    assert response.status_code == 201
    assert response.json()["role"] == "librarian"
    assert response.json()["campus_id"] == "B"

    login = client.post(
        "/api/auth/login",
        json={"email": "new@example.com", "password": PASSWORD},
    )

    assert login.status_code == 200
    assert login.json()["user"]["role"] == "librarian"


def test_librarian_needs_a_campus(client, admin):
    assert create(client, admin, role="librarian").status_code == 422


def test_service_role_cannot_be_given_to_a_person(client, admin):
    assert create(client, admin, role="service").status_code == 422


def test_duplicate_email_is_rejected(client, admin):
    assert create(client, admin).status_code == 201
    assert create(client, admin).status_code == 409


@pytest.mark.parametrize("role", ["student", "librarian"])
def test_only_admins_manage_users(client, role):
    caller = add_user(client, f"{role}@example.com", role, "A")

    response = create(client, caller, role="librarian", campus_id="A")

    assert response.status_code == 403


def test_admin_deactivates_a_student(client, admin):
    student = add_user(client, "s@example.com")

    response = client.patch(
        f"/api/admin/users/{student.id}",
        json={"is_active": False},
        headers=bearer(client, admin),
    )

    assert response.status_code == 200
    assert response.json()["is_active"] is False

    eligibility = client.get(
        f"/api/auth/users/{student.id}/eligibility",
        headers=bearer(client, admin),
    )

    assert eligibility.json()["active"] is False


def test_admin_promotes_student_to_librarian(client, admin):
    student = add_user(client, "s@example.com")

    response = client.patch(
        f"/api/admin/users/{student.id}",
        json={"role": "librarian", "campus_id": "C"},
        headers=bearer(client, admin),
    )

    assert response.status_code == 200
    assert response.json()["role"] == "librarian"
    assert response.json()["campus_id"] == "C"


def test_promoting_to_librarian_without_campus_is_rejected(client, admin):
    student = add_user(client, "s@example.com")

    response = client.patch(
        f"/api/admin/users/{student.id}",
        json={"role": "librarian"},
        headers=bearer(client, admin),
    )

    assert response.status_code == 422


def test_admin_cannot_lock_themselves_out(client, admin):
    for change in ({"is_active": False}, {"role": "student"}):
        response = client.patch(
            f"/api/admin/users/{admin.id}",
            json=change,
            headers=bearer(client, admin),
        )

        assert response.status_code == 409


def test_update_unknown_user_is_404(client, admin):
    response = client.patch(
        "/api/admin/users/00000000-0000-0000-0000-000000000000",
        json={"is_active": False},
        headers=bearer(client, admin),
    )

    assert response.status_code == 404


def test_create_admin_command_creates_and_promotes(client):
    engine = client.app.state.engine

    with Session(engine) as session:
        created = create_or_promote_admin(session, "root@example.com", PASSWORD)

        assert created.role == "admin"
        assert verify_password(PASSWORD, created.password_hash)

    student = add_user(client, "s@example.com", is_active=False)

    with Session(engine) as session:
        promoted = create_or_promote_admin(session, "s@example.com", None)

        assert promoted.id == student.id
        assert promoted.role == "admin"
        assert promoted.is_active is True

    with Session(engine) as session:
        with pytest.raises(ValueError):
            create_or_promote_admin(session, "nobody@example.com", None)

        assert session.query(User).filter_by(email="nobody@example.com").count() == 0


def audit(client, admin, **params):
    response = client.get("/api/admin/audit", params=params, headers=bearer(client, admin))
    assert response.status_code == 200

    return response.json()["items"]


def test_creating_a_user_is_audited(client, admin):
    created = create(client, admin, role="librarian", campus_id="A").json()

    [entry] = audit(client, admin)

    assert entry["action"] == "USER_CREATED"
    assert entry["actor_id"] == str(admin.id)
    assert entry["target_user_id"] == created["id"]
    assert entry["details"] == {"email": "new@example.com", "role": "librarian", "campus_id": "A"}
    assert "password" not in str(entry)


def test_blocking_and_unblocking_are_audited_with_the_change(client, admin):
    student = add_user(client, "s@example.com")
    url = f"/api/admin/users/{student.id}"

    client.patch(url, json={"is_active": False}, headers=bearer(client, admin))
    client.patch(url, json={"is_active": True}, headers=bearer(client, admin))
    client.patch(url, json={"role": "librarian", "campus_id": "B"}, headers=bearer(client, admin))

    entries = audit(client, admin, user_id=str(student.id))

    assert [e["action"] for e in entries] == ["ROLE_CHANGED", "USER_UNBLOCKED", "USER_BLOCKED"]
    assert entries[2]["details"] == {"is_active": [True, False]}
    assert entries[0]["details"] == {"role": ["student", "librarian"], "campus_id": [None, "B"]}


def test_patch_that_changes_nothing_writes_no_audit_row(client, admin):
    student = add_user(client, "s@example.com")

    client.patch(
        f"/api/admin/users/{student.id}",
        json={"is_active": True},
        headers=bearer(client, admin),
    )

    assert audit(client, admin) == []


def test_refused_change_writes_no_audit_row(client, admin):
    student = add_user(client, "s@example.com")

    response = client.patch(
        f"/api/admin/users/{student.id}",
        json={"role": "librarian"},
        headers=bearer(client, admin),
    )

    assert response.status_code == 422
    assert audit(client, admin) == []


def test_audit_log_is_admin_only(client):
    librarian = add_user(client, "lib@example.com", "librarian", "A")

    response = client.get("/api/admin/audit", headers=bearer(client, librarian))

    assert response.status_code == 403


def test_create_admin_command_is_audited_without_actor(client, admin):
    with Session(client.app.state.engine) as session:
        create_or_promote_admin(session, "root@example.com", PASSWORD)

    [entry] = audit(client, admin)

    assert entry["action"] == "ADMIN_CREATED"
    assert entry["actor_id"] is None
