"""Loan workflow against the real Postgres campus databases.

These cover what the SQLite tests in tests/backend cannot: the partial
unique index, SELECT ... FOR UPDATE under concurrent borrows, and the
outbox worker and cross-campus returns between running campus APIs.
"""

import time
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest

from conftest import api_request, connect_database


PASSWORD = "correct-horse-battery-staple"
CONCURRENT_BORROWS = 8


def register_user(role="student", campus_id=None):
    email = f"{role}-{uuid.uuid4().hex}@example.com"

    status, user = api_request(
        "/api/auth/register",
        method="POST",
        payload={"email": email, "password": PASSWORD},
    )
    assert status == 201

    if role != "student" or campus_id is not None:
        with connect_database("USERS", "users-db-primary") as connection:
            connection.execute(
                "UPDATE users SET role = %s, campus_id = %s WHERE id = %s",
                (role, campus_id, user["id"]),
            )

    status, login = api_request(
        "/api/auth/login",
        method="POST",
        payload={"email": email, "password": PASSWORD},
    )
    assert status == 200

    return user["id"], login["access_token"]


@pytest.fixture(scope="module")
def librarian_a():
    return register_user("librarian", "A")[1]


@pytest.fixture(scope="module")
def librarian_b():
    return register_user("librarian", "B")[1]


@pytest.fixture
def student_id():
    return register_user()[0]


def create_copy(token, slug="a"):
    status, copy = api_request(
        f"/api/campuses/{slug}/copies",
        method="POST",
        payload={"catalogue_book_id": str(uuid.uuid4())},
        token=token,
    )
    assert status == 201, copy

    return copy


def borrow(token, barcode, user_id, slug="a"):
    return api_request(
        f"/api/campuses/{slug}/loans",
        method="POST",
        payload={"barcode": barcode, "user_id": user_id},
        token=token,
    )


def open_loans_for(copy_id):
    with connect_database("CAMPUS_A", "campus-a-db") as connection:
        return connection.execute(
            "SELECT count(*) FROM loans WHERE copy_id = %s AND returned_at IS NULL",
            (copy_id,),
        ).fetchone()[0]


def wait_for(check, timeout=20):
    deadline = time.monotonic() + timeout
    result = check()

    while not result and time.monotonic() < deadline:
        time.sleep(0.5)
        result = check()

    return result


def test_active_loan_index_is_partial_and_unique():
    with connect_database("CAMPUS_A", "campus-a-db") as connection:
        rows = connection.execute(
            "SELECT indexdef FROM pg_indexes WHERE tablename = 'loans'"
        ).fetchall()

    definitions = [row[0] for row in rows]

    assert any(
        "UNIQUE" in definition
        and "(copy_id)" in definition
        and "returned_at IS NULL" in definition
        for definition in definitions
    ), definitions


def test_second_open_loan_for_a_copy_is_rejected_by_postgres(
    librarian_a,
    student_id,
):
    copy = create_copy(librarian_a)
    status, _ = borrow(librarian_a, copy["barcode"], student_id)
    assert status == 201

    # Go around the API: the index alone must refuse a second open loan.
    with connect_database("CAMPUS_A", "campus-a-db") as connection:
        columns = connection.execute(
            "SELECT user_id, loaned_at, due_at, status FROM loans "
            "WHERE copy_id = %s",
            (copy["id"],),
        ).fetchone()

        with pytest.raises(Exception, match="unique|duplicate"):
            connection.execute(
                "INSERT INTO loans (id, copy_id, user_id, loaned_at, due_at, status) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (str(uuid.uuid4()), copy["id"], *columns),
            )


def test_concurrent_borrows_of_one_copy_create_one_loan(librarian_a):
    copy = create_copy(librarian_a)
    students = [register_user()[0] for _ in range(CONCURRENT_BORROWS)]

    with ThreadPoolExecutor(max_workers=CONCURRENT_BORROWS) as pool:
        results = list(
            pool.map(
                lambda user_id: borrow(librarian_a, copy["barcode"], user_id),
                students,
            )
        )

    statuses = sorted(status for status, _ in results)

    assert statuses.count(201) == 1, results
    assert statuses.count(409) == CONCURRENT_BORROWS - 1, results
    assert open_loans_for(copy["id"]) == 1


def test_borrow_reaches_other_campuses_through_the_outbox(
    librarian_a,
    student_id,
):
    copy = create_copy(librarian_a)
    status, _ = borrow(librarian_a, copy["barcode"], student_id)
    assert status == 201

    def campus_a_seen_from(slug):
        status, payload = api_request(
            f"/api/campuses/{slug}/availability/{copy['catalogue_book_id']}",
            token=librarian_a,
        )
        assert status == 200

        entry = next(c for c in payload["campuses"] if c["campus_id"] == "A")
        statuses = [c["status"] for c in entry["copies"]]

        return not entry["authoritative"] and statuses == ["LOANED"]

    assert wait_for(lambda: campus_a_seen_from("b"))
    assert wait_for(lambda: campus_a_seen_from("c"))

    with connect_database("CAMPUS_A", "campus-a-db") as connection:
        unsent = connection.execute(
            "SELECT count(*) FROM outbox_events "
            "WHERE payload->>'copy_id' = %s AND sent_at IS NULL",
            (copy["id"],),
        ).fetchone()[0]

    assert unsent == 0


def test_return_at_another_campus_closes_the_owner_loan(
    librarian_a,
    librarian_b,
    student_id,
):
    copy = create_copy(librarian_a)
    status, _ = borrow(librarian_a, copy["barcode"], student_id)
    assert status == 201

    status, receipt = api_request(
        "/api/campuses/b/returns",
        method="POST",
        payload={"barcode": copy["barcode"]},
        token=librarian_b,
    )

    assert status == 200, receipt
    assert receipt["status"] == "FORWARDED"
    assert receipt["owner_campus"] == "A"
    assert open_loans_for(copy["id"]) == 0

    status, owner_copy = api_request(
        f"/api/campuses/a/copies/{copy['id']}",
        token=librarian_a,
    )
    assert status == 200
    assert owner_copy["status"] == "IN_TRANSIT"

    with connect_database("CAMPUS_A", "campus-a-db") as connection:
        returned_at_campus = connection.execute(
            "SELECT returned_at_campus FROM loans WHERE copy_id = %s",
            (copy["id"],),
        ).fetchone()[0]

    assert returned_at_campus == "B"


def test_borrow_gives_up_on_a_locked_copy_instead_of_hanging(librarian_a, student_id):
    import threading

    copy = create_copy(librarian_a)
    locked, release = threading.Event(), threading.Event()

    def hold_lock():
        with connect_database("CAMPUS_A", "campus-a-db") as connection:
            connection.autocommit = False
            connection.execute(
                "SELECT id FROM physical_copies WHERE id = %s FOR UPDATE", (copy["id"],)
            )
            locked.set()
            release.wait(timeout=20)
            connection.rollback()

    holder = threading.Thread(target=hold_lock)
    holder.start()
    assert locked.wait(timeout=10)

    try:
        started = time.monotonic()
        status, body = borrow(librarian_a, copy["barcode"], student_id)
        waited = time.monotonic() - started
    finally:
        release.set()
        holder.join()

    assert status == 409, body
    assert 2 < waited < 10
    assert open_loans_for(copy["id"]) == 0

    status, _ = borrow(librarian_a, copy["barcode"], student_id)
    assert status == 201
