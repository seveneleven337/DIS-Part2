"""2PC copy transfers against the real campus databases.

Checks what the SQLite tests can't: PREPARE TRANSACTION / COMMIT PREPARED
in Postgres, that nothing stays prepared afterwards, and that the owner
gives up with lock_timeout instead of hanging when the copy row is locked.
"""

import threading
import uuid

from conftest import api_request, connect_database
from test_campus_loans import create_copy, register_user


def prepared_transactions(prefix, host):
    with connect_database(prefix, host) as connection:
        return connection.execute(
            "SELECT gid FROM pg_prepared_xacts WHERE gid LIKE 'xfer-%'"
        ).fetchall()


def copy_status(prefix, host, barcode):
    with connect_database(prefix, host) as connection:
        row = connection.execute(
            "SELECT status FROM physical_copies WHERE barcode = %s",
            (barcode,),
        ).fetchone()

    return row[0] if row else None


def start_transfer(token, barcode, destination="B"):
    return api_request(
        "/api/campuses/a/transfers",
        method="POST",
        payload={"barcode": barcode, "destination_campus": destination},
        token=token,
    )


def test_transfer_moves_copy_between_campus_databases():
    admin = register_user("admin")[1]
    librarian_a = register_user("librarian", "A")[1]
    copy = create_copy(librarian_a)

    status, transfer = start_transfer(admin, copy["barcode"])

    assert status == 201, transfer
    assert transfer["state"] == "DONE"

    new_barcode = transfer["destination_barcode"]
    assert new_barcode.startswith("B-")

    assert copy_status("CAMPUS_A", "campus-a-db", copy["barcode"]) == "TRANSFERRED"
    assert copy_status("CAMPUS_B", "campus-b-db", new_barcode) == "AVAILABLE"

    with connect_database("CAMPUS_B", "campus-b-db") as connection:
        book_id = connection.execute(
            "SELECT catalogue_book_id FROM physical_copies WHERE barcode = %s",
            (new_barcode,),
        ).fetchone()[0]

    assert str(book_id) == copy["catalogue_book_id"]
    assert prepared_transactions("CAMPUS_A", "campus-a-db") == []
    assert prepared_transactions("CAMPUS_B", "campus-b-db") == []


def test_librarian_cannot_transfer():
    librarian_a = register_user("librarian", "A")[1]
    copy = create_copy(librarian_a)

    status, _ = start_transfer(librarian_a, copy["barcode"])

    assert status == 403


def test_locked_copy_makes_the_transfer_give_up_not_hang():
    admin = register_user("admin")[1]
    librarian_a = register_user("librarian", "A")[1]
    copy = create_copy(librarian_a)
    locked = threading.Event()
    release = threading.Event()

    def hold_lock():
        with connect_database("CAMPUS_A", "campus-a-db") as connection:
            connection.autocommit = False
            connection.execute(
                "SELECT id FROM physical_copies WHERE barcode = %s FOR UPDATE",
                (copy["barcode"],),
            )
            locked.set()
            release.wait(timeout=20)
            connection.rollback()

    holder = threading.Thread(target=hold_lock)
    holder.start()
    assert locked.wait(timeout=10)

    try:
        status, body = start_transfer(admin, copy["barcode"])
    finally:
        release.set()
        holder.join()

    assert status == 409, body
    assert copy_status("CAMPUS_A", "campus-a-db", copy["barcode"]) == "AVAILABLE"
    assert prepared_transactions("CAMPUS_A", "campus-a-db") == []

    # Once the lock is gone the same copy transfers fine.
    status, transfer = start_transfer(admin, copy["barcode"], destination="C")

    assert status == 201, transfer
    assert transfer["destination_barcode"].startswith("C-")


def test_transferred_copy_shows_up_at_destination_availability():
    admin = register_user("admin")[1]
    librarian_a = register_user("librarian", "A")[1]
    copy = create_copy(librarian_a)

    status, transfer = start_transfer(admin, copy["barcode"])
    assert status == 201

    status, availability = api_request(
        f"/api/campuses/b/availability/{copy['catalogue_book_id']}",
        token=librarian_a,
    )
    assert status == 200

    own = next(c for c in availability["campuses"] if c["campus_id"] == "B")

    assert [c["barcode"] for c in own["copies"]] == [transfer["destination_barcode"]]
    assert uuid.UUID(transfer["id"])
