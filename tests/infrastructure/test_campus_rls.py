"""Row-level security on campus loans, checked on the real database.

Connects as the campus API's own role, because a superuser is never
subject to RLS.
"""

import os
import uuid

import psycopg
import pytest

from conftest import api_request
from test_campus_loans import borrow, create_copy, register_user


def api_role_connection():
    return psycopg.connect(
        host="campus-a-db",
        port=5432,
        dbname=os.environ["CAMPUS_A_DB_NAME"],
        user=os.environ["CAMPUS_A_API_DB_USER"],
        password=os.environ["CAMPUS_A_API_DB_PASSWORD"],
        connect_timeout=5,
    )


def visible_loans(db_role=None, user_id=None):
    """Count loans the API role sees with the given transaction settings."""
    with api_role_connection() as connection:
        if db_role is not None:
            connection.execute("SELECT set_config('app.db_role', %s, true)", (db_role,))

        if user_id is not None:
            connection.execute("SELECT set_config('app.user_id', %s, true)", (user_id,))

        rows = connection.execute("SELECT DISTINCT user_id FROM loans").fetchall()

    return {str(row[0]) for row in rows}


@pytest.fixture(scope="module")
def two_students_with_loans():
    librarian = register_user("librarian", "A")[1]
    students = [register_user() for _ in range(2)]

    for user_id, _token in students:
        copy = create_copy(librarian)
        status, _ = borrow(librarian, copy["barcode"], user_id)
        assert status == 201

    return students


def test_loans_table_forces_row_level_security():
    with api_role_connection() as connection:
        enabled, forced = connection.execute(
            "SELECT relrowsecurity, relforcerowsecurity FROM pg_class WHERE relname = 'loans'"
        ).fetchone()

    assert enabled and forced


def test_student_sees_only_own_loans(two_students_with_loans):
    (first, _), (second, _) = two_students_with_loans

    assert visible_loans("student", first) == {first}
    assert visible_loans("student", second) == {second}


def test_no_role_sees_nothing(two_students_with_loans):
    assert visible_loans() == set()
    assert visible_loans("student") == set()
    assert visible_loans("not-a-role", str(uuid.uuid4())) == set()


def test_staff_sees_everyone(two_students_with_loans):
    (first, _), (second, _) = two_students_with_loans

    assert {first, second} <= visible_loans("staff")


def test_student_role_cannot_write_loans(two_students_with_loans):
    first, _ = two_students_with_loans[0]

    with api_role_connection() as connection:
        connection.execute("SELECT set_config('app.db_role', 'student', true)")
        connection.execute("SELECT set_config('app.user_id', %s, true)", (first,))

        # The student can see this row, but the WITH CHECK part refuses
        # the write, so this raises instead of quietly updating nothing.
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            connection.execute(
                "UPDATE loans SET due_at = due_at + interval '1 year' WHERE user_id = %s",
                (first,),
            )


def test_my_loans_endpoint_still_works_for_students(two_students_with_loans):
    user_id, token = two_students_with_loans[0]

    status, page = api_request("/api/campuses/a/loans/me", token=token)

    assert status == 200
    assert {loan["user_id"] for loan in page["items"]} == {user_id}
