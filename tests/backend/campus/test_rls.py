"""Row-level security wiring. The policy itself is tested on Postgres in
tests/infrastructure/test_campus_rls.py; SQLite has no RLS."""

from uuid import uuid4

import pytest
from fastapi import Depends

from backend.campus.rls import DB_ROLE, DB_USER_ID, SYSTEM, db_role_for, get_campus_db_session
from campus_helpers import auth_headers, service_headers


@pytest.mark.parametrize(
    ("token_role", "db_role"),
    [
        ("admin", "staff"),
        ("librarian", "staff"),
        ("service", "system"),
        ("student", "student"),
        ("something-else", None),
        (None, None),
    ],
)
def test_token_roles_map_to_database_roles(token_role, db_role):
    assert db_role_for(token_role) == db_role


@pytest.fixture
def session_info(campus_client):
    """Adds a test-only route that reports what the campus session carries."""
    app = campus_client.app

    @app.get("/test/session-info")
    def report(session=Depends(get_campus_db_session)):
        return {key: str(value) for key, value in session.info.items()}

    def call(headers=None):
        return campus_client.get("/test/session-info", headers=headers or {}).json()

    return call


def test_student_session_carries_role_and_user_id(campus_client, session_info):
    user_id = uuid4()

    info = session_info(auth_headers(campus_client, "student", user_id=user_id))

    assert info == {DB_ROLE: "student", DB_USER_ID: str(user_id)}


def test_librarian_session_is_staff(campus_client, session_info):
    info = session_info(auth_headers(campus_client, "librarian", campus="A"))

    assert info[DB_ROLE] == "staff"


def test_peer_service_session_is_system(campus_client, session_info):
    assert session_info(service_headers(campus_client, "B"))[DB_ROLE] == "system"


@pytest.mark.parametrize(
    "headers",
    [None, {"Authorization": "Bearer not-a-token"}, {"Authorization": "Basic abc"}],
)
def test_no_or_bad_token_gets_no_role(session_info, headers):
    assert session_info(headers) == {}


def test_campus_routes_use_the_rls_session(campus_client):
    from library_backend.database import get_db_session

    assert campus_client.app.dependency_overrides[get_db_session] is get_campus_db_session


def test_background_work_uses_a_system_session(campus_client):
    with campus_client.app.state.system_session_factory() as session:
        assert session.info[DB_ROLE] == SYSTEM
