from uuid import uuid4

from backend.campus.models import CopyStatus
from backend.campus.workers.sync_worker import run_once
from campus_helpers import (
    InProcessPeers,
    auth_headers,
    borrow,
    insert_copy,
    service_headers,
    use_fake_users_client,
)


def availability(client, book_id, role="student"):
    return client.get(
        f"/api/campus/availability/{book_id}",
        headers=auth_headers(client, role),
    )


def by_campus(body):
    return {entry["campus_id"]: entry for entry in body["campuses"]}


def remote_event(book_id, source, status, version=1, copy_id=None, barcode=None):
    return {
        "event_id": str(uuid4()),
        "event_type": "AVAILABILITY_CHANGED",
        "source_campus": source,
        "copy_id": str(copy_id or uuid4()),
        "catalogue_book_id": str(book_id),
        "barcode": barcode or f"{source}-000001",
        "status": status,
        "version": version,
        "occurred_at": "2026-01-01T00:00:00+00:00",
    }


def test_local_copies_are_listed_first_and_authoritative(campus_client):
    book_id = uuid4()
    insert_copy(campus_client, "A-000001", book_id, CopyStatus.AVAILABLE)
    insert_copy(campus_client, "A-000002", book_id, CopyStatus.LOANED)
    insert_copy(campus_client, "A-000003", uuid4(), CopyStatus.AVAILABLE)

    response = availability(campus_client, book_id)

    assert response.status_code == 200
    body = response.json()
    assert body["catalogue_book_id"] == str(book_id)
    assert body["campus_id"] == "A"
    assert [entry["campus_id"] for entry in body["campuses"]] == ["A", "B", "C"]

    local = body["campuses"][0]
    assert local["authoritative"] is True
    assert (local["available"], local["total"]) == (1, 2)
    assert [copy["barcode"] for copy in local["copies"]] == [
        "A-000001",
        "A-000002",
    ]
    assert local["copies"][0]["shelf_location"] == "SHELF-1"


def test_unknown_campuses_show_as_empty_hints(campus_client):
    body = availability(campus_client, uuid4()).json()

    for campus in ("B", "C"):
        entry = by_campus(body)[campus]
        assert entry["authoritative"] is False
        assert (entry["available"], entry["total"]) == (0, 0)
        assert entry["copies"] == []
        assert entry["last_updated_at"] is None


def test_remote_availability_is_included(campus_client):
    book_id = uuid4()

    for event in (
        remote_event(book_id, "B", "AVAILABLE", barcode="B-000001"),
        remote_event(book_id, "B", "LOANED", barcode="B-000002"),
        remote_event(book_id, "C", "IN_TRANSIT", barcode="C-000001"),
        remote_event(uuid4(), "C", "AVAILABLE", barcode="C-000002"),
    ):
        response = campus_client.post(
            "/api/campus/internal/events",
            json=event,
            headers=service_headers(campus_client, event["source_campus"]),
        )
        assert response.status_code == 200

    entries = by_campus(availability(campus_client, book_id).json())

    assert (entries["B"]["available"], entries["B"]["total"]) == (1, 2)
    assert (entries["C"]["available"], entries["C"]["total"]) == (0, 1)
    assert entries["C"]["copies"][0]["status"] == "IN_TRANSIT"
    assert entries["B"]["last_updated_at"] is not None
    assert entries["A"]["total"] == 0


def test_end_to_end_borrow_at_b_shows_up_at_a(campus_client_factory):
    a, b, c = (campus_client_factory(x) for x in "ABC")
    book_id = uuid4()

    use_fake_users_client(b)
    insert_copy(b, "B-000001", book_id)
    borrow(b, "B-000001", uuid4(), auth_headers(b, "librarian", campus="B"))
    run_once(
        b.app.state.session_factory,
        b.app.state.settings,
        InProcessPeers("B", {"A": a, "C": c}),
    )

    entries = by_campus(availability(a, book_id).json())

    assert entries["B"]["copies"][0]["barcode"] == "B-000001"
    assert entries["B"]["copies"][0]["status"] == "LOANED"
    assert entries["B"]["available"] == 0


def test_availability_requires_authentication(campus_client):
    response = campus_client.get(f"/api/campus/availability/{uuid4()}")

    assert response.status_code == 401


def test_availability_rejects_invalid_book_id(campus_client):
    response = campus_client.get(
        "/api/campus/availability/not-a-uuid",
        headers=auth_headers(campus_client, "student"),
    )

    assert response.status_code == 422
