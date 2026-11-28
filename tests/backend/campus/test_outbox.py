from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from backend.campus.events import AVAILABILITY_CHANGED, peer_campuses
from backend.campus.models import InboxEvent, Loan
from campus_helpers import (
    auth_headers,
    borrow,
    insert_copy,
    outbox_rows,
    use_fake_users_client,
    users_api_down,
)


def staff(client, campus="A"):
    return auth_headers(client, "librarian", campus=campus)


def events_by_id(rows):
    grouped = {}

    for row in rows:
        grouped.setdefault(row.event_id, []).append(row)

    return grouped


@pytest.mark.parametrize(
    ("campus_id", "expected"),
    [("A", ["B", "C"]), ("B", ["A", "C"]), ("C", ["A", "B"])],
)
def test_peer_campuses(campus_id, expected):
    assert peer_campuses(campus_id) == expected


def test_sync_tables_exist(campus_client):
    tables = inspect(campus_client.app.state.engine).get_table_names()

    assert "outbox_events" in tables
    assert "inbox_events" in tables


def test_borrow_writes_one_outbox_row_per_peer(campus_client):
    use_fake_users_client(campus_client)
    physical_copy = insert_copy(campus_client, barcode="A-000001")

    borrow(campus_client, "A-000001", uuid4(), staff(campus_client))

    rows = outbox_rows(campus_client)

    assert sorted(row.destination_campus for row in rows) == ["B", "C"]
    assert len({row.event_id for row in rows}) == 1

    row = rows[0]
    assert row.event_type == AVAILABILITY_CHANGED
    assert row.sent_at is None
    assert row.attempts == 0
    assert row.payload == {
        "event_id": str(row.event_id),
        "event_type": AVAILABILITY_CHANGED,
        "source_campus": "A",
        "copy_id": str(physical_copy.id),
        "catalogue_book_id": str(physical_copy.catalogue_book_id),
        "barcode": "A-000001",
        "status": "LOANED",
        "version": 1,
        "occurred_at": row.payload["occurred_at"],
    }


def test_return_writes_newer_version(campus_client):
    use_fake_users_client(campus_client)
    insert_copy(campus_client, barcode="A-000001")
    headers = staff(campus_client)

    borrow(campus_client, "A-000001", uuid4(), headers)
    campus_client.post(
        "/api/campus/returns",
        json={"barcode": "A-000001"},
        headers=headers,
    )

    events = list(events_by_id(outbox_rows(campus_client)).values())

    assert len(events) == 2
    assert [rows[0].payload["status"] for rows in events] == [
        "LOANED",
        "AVAILABLE",
    ]
    assert [rows[0].payload["version"] for rows in events] == [1, 2]


@pytest.mark.parametrize(
    "fake_factory",
    [users_api_down, None],
    ids=["users-api-down", "already-loaned"],
)
def test_refused_borrow_writes_no_outbox_rows(campus_client, fake_factory):
    from backend.campus.models import CopyStatus

    if fake_factory is None:
        use_fake_users_client(campus_client)
        insert_copy(campus_client, barcode="A-000001", status=CopyStatus.LOANED)
    else:
        use_fake_users_client(campus_client, fake_factory())
        insert_copy(campus_client, barcode="A-000001")

    response = borrow(campus_client, "A-000001", uuid4(), staff(campus_client))

    assert response.status_code in (409, 503)
    assert outbox_rows(campus_client) == []


def test_outbox_row_rolls_back_with_failed_borrow(campus_client):
    """The unique index refuses the loan at commit; the event must vanish
    with it, proving both are in one transaction."""
    use_fake_users_client(campus_client)
    physical_copy = insert_copy(campus_client, barcode="A-000001")

    with campus_client.app.state.session_factory() as session:
        session.add(
            Loan(
                user_id=uuid4(),
                copy_id=physical_copy.id,
                loaned_at=physical_copy.created_at,
                due_at=physical_copy.created_at + timedelta(days=1),
            )
        )
        session.commit()

    response = borrow(campus_client, "A-000001", uuid4(), staff(campus_client))

    assert response.status_code == 409
    assert outbox_rows(campus_client) == []


def test_failed_return_writes_no_outbox_rows(campus_client):
    insert_copy(campus_client, barcode="A-000001")

    response = campus_client.post(
        "/api/campus/returns",
        json={"barcode": "A-000001"},
        headers=staff(campus_client),
    )

    assert response.status_code == 409
    assert outbox_rows(campus_client) == []


def test_new_copy_is_announced(campus_client_factory):
    client = campus_client_factory("B")

    response = client.post(
        "/api/campus/copies",
        json={"catalogue_book_id": str(uuid4())},
        headers=staff(client, "B"),
    )

    rows = outbox_rows(client)

    assert response.status_code == 201
    assert sorted(row.destination_campus for row in rows) == ["A", "C"]
    assert rows[0].payload["copy_id"] == response.json()["id"]
    assert rows[0].payload["status"] == "AVAILABLE"
    assert rows[0].payload["version"] == 1
    assert rows[0].payload["source_campus"] == "B"


def test_status_patch_is_announced_but_shelf_move_is_not(campus_client):
    physical_copy = insert_copy(campus_client, barcode="A-000001")
    headers = staff(campus_client)
    url = f"/api/campus/copies/{physical_copy.id}"

    campus_client.patch(url, json={"shelf_location": "X-1"}, headers=headers)
    assert outbox_rows(campus_client) == []

    campus_client.patch(url, json={"status": "MAINTENANCE"}, headers=headers)
    rows = outbox_rows(campus_client)
    assert len(rows) == 2
    assert rows[0].payload["status"] == "MAINTENANCE"

    campus_client.patch(url, json={"status": "MAINTENANCE"}, headers=headers)
    assert len(outbox_rows(campus_client)) == 2


def test_inbox_rejects_duplicate_event_ids(campus_client):
    event_id = uuid4()

    with campus_client.app.state.session_factory() as session:
        session.add(
            InboxEvent(
                event_id=event_id,
                event_type=AVAILABILITY_CHANGED,
                source_campus="B",
            )
        )
        session.commit()

        session.add(
            InboxEvent(
                event_id=event_id,
                event_type=AVAILABILITY_CHANGED,
                source_campus="B",
            )
        )

        with pytest.raises(IntegrityError):
            session.commit()
