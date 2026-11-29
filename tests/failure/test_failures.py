"""What happens when parts of the system are down (Part 2 plan, demo 7:30).

Each test stops one or more real containers, checks the behaviour the
design promises, and starts them again.
"""

import time

from conftest import api, borrow, docker, new_copy, stopped, wait_until


def test_users_api_down_blocks_lending_but_not_search_or_returns(make_user):
    librarian_id, librarian = make_user("librarian", "A")
    student_id, student = make_user()
    on_loan = new_copy(librarian)
    assert borrow(librarian, on_loan["barcode"], student_id)[0] == 201
    shelf = new_copy(librarian)

    with stopped("library-users-api"):
        # Lending needs the Users API to check the borrower: refused.
        status, body, _ = borrow(librarian, shelf["barcode"], student_id)
        assert status == 503, body

        # Tokens are checked locally, so search and returns still work.
        assert api("/api/catalogue/books?q=a", token=student)[0] == 200
        status, body, _ = api(
            "/api/campuses/a/returns", "POST", {"barcode": on_loan["barcode"]}, librarian
        )
        assert status == 200, body

    # And lending works again once it's back.
    assert borrow(librarian, shelf["barcode"], student_id)[0] == 201


def test_return_while_owner_is_down_waits_and_keeps_the_real_time(make_user):
    _, librarian_a = make_user("librarian", "A")
    _, librarian_b = make_user("librarian", "B")
    student_id, _ = make_user()
    copy = new_copy(librarian_a)
    assert borrow(librarian_a, copy["barcode"], student_id)[0] == 201

    with stopped("library-campus-a-api"):
        status, receipt, _ = api(
            "/api/campuses/b/returns", "POST", {"barcode": copy["barcode"]}, librarian_b
        )
        assert status == 202, receipt
        assert receipt["status"] == "PENDING"
        handed_in_at = receipt["returned_at"]
        time.sleep(3)

    def owner_closed_loan():
        status, page, _ = api(f"/api/campuses/a/loans?user_id={student_id}", token=librarian_a)
        loans = [loan for loan in (page or {}).get("items", []) if loan["barcode"] == copy["barcode"]]
        return status == 200 and loans and loans[0]["returned_at"] is not None

    wait_until(owner_closed_loan, timeout=90, what="campus A to close the loan")

    status, page, _ = api(f"/api/campuses/a/loans?user_id={student_id}", token=librarian_a)
    loan = next(loan for loan in page["items"] if loan["barcode"] == copy["barcode"])

    assert loan["returned_at_campus"] == "B"
    # The hand-in time from campus B, not the moment A came back.
    assert loan["returned_at"][:19] == handed_in_at[:19]


def test_catalogue_reads_survive_replicas_going_down(make_user):
    _, student = make_user()

    def source():
        status, _, headers = api("/api/catalogue/books?q=a", token=student)
        assert status == 200
        return headers.get("X-Catalogue-Source")

    with stopped("library-catalogue-db-replica-a", "library-catalogue-db-replica-b"):
        assert {source() for _ in range(4)} == {"catalogue-db-replica-c"}

        with stopped("library-catalogue-db-replica-c"):
            assert {source() for _ in range(3)} == {"primary"}


def test_transfer_to_a_campus_that_is_down_rolls_back(make_user, admin_token):
    _, librarian_a = make_user("librarian", "A")
    copy = new_copy(librarian_a)

    with stopped("library-campus-b-api"):
        status, body, _ = api(
            "/api/campuses/a/transfers",
            "POST",
            {"barcode": copy["barcode"], "destination_campus": "B"},
            admin_token,
        )
        assert status == 409, body
        transfer_id = body["detail"]["transfer_id"]

        # The owner already rolled back its half: the copy is lendable.
        status, owner_copy, _ = api(f"/api/campuses/a/copies/{copy['id']}", token=librarian_a)
        assert owner_copy["status"] == "AVAILABLE"

    def closed():
        status, transfer, _ = api(f"/api/campuses/a/transfers/{transfer_id}", token=admin_token)
        return status == 200 and transfer["state"] == "ABORTED"

    wait_until(closed, timeout=60, what="the transfer to be closed as ABORTED")


def test_availability_reaches_a_campus_that_was_down(make_user):
    _, librarian_a = make_user("librarian", "A")
    _, student = make_user()
    student_id = make_user()[0]
    copy = new_copy(librarian_a)

    def seen_at_c(expected):
        status, availability, _ = api(
            f"/api/campuses/c/availability/{copy['catalogue_book_id']}", token=student
        )
        if status != 200:
            return False
        entry = next(c for c in availability["campuses"] if c["campus_id"] == "A")
        return [c["status"] for c in entry["copies"]] == expected

    wait_until(lambda: seen_at_c(["AVAILABLE"]), timeout=30, what="the new copy at C")

    with stopped("library-campus-c-api"):
        assert borrow(librarian_a, copy["barcode"], student_id)[0] == 201
        time.sleep(5)

    # The outbox kept retrying with backoff and catches up.
    wait_until(lambda: seen_at_c(["LOANED"]), timeout=120, what="C to hear about the loan")


def test_users_writes_wait_for_the_sync_standby(make_user, admin_token):
    """Synchronous replication: no standby, no commit (consistency first)."""
    student_id, _ = make_user()

    with stopped("library-users-db-standby"):
        status, _, _ = api(
            f"/api/admin/users/{student_id}",
            "PATCH",
            {"is_active": False},
            admin_token,
            timeout=5,
        )
        # The commit waits for the standby, so the request doesn't finish.
        assert status is None

    def blocked():
        output = docker(
            "exec", "library-users-db-standby", "sh", "-c",
            f"psql -U \"$POSTGRES_USER\" -d \"$POSTGRES_DB\" -Atc "
            f"\"select is_active from users where id = '{student_id}'\"",
        )
        return output.strip() == "f"

    # Once the standby is back the waiting commit goes through, on both.
    wait_until(blocked, timeout=60, what="the block to reach the standby")
