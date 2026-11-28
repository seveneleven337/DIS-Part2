from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
import pytest
from sqlalchemy import select

from backend.campus.models import InboxEvent, RemoteAvailability
from library_backend.security.service_tokens import service_subject
from library_backend.security.tokens import create_access_token
from campus_helpers import auth_headers, service_headers


URL = "/api/campus/internal/events"


def make_event(source="B", copy_id=None, version=1, status="AVAILABLE", **extra):
    return {
        "event_id": str(uuid4()),
        "event_type": "AVAILABILITY_CHANGED",
        "source_campus": source,
        "copy_id": str(copy_id or uuid4()),
        "catalogue_book_id": str(extra.pop("catalogue_book_id", uuid4())),
        "barcode": extra.pop("barcode", f"{source}-000001"),
        "status": status,
        "version": version,
        "occurred_at": datetime.now(timezone.utc).isoformat(),
        **extra,
    }


def remote_rows(client):
    with client.app.state.session_factory() as session:
        return list(session.scalars(select(RemoteAvailability)))


def inbox_ids(client):
    with client.app.state.session_factory() as session:
        return {row.event_id for row in session.scalars(select(InboxEvent))}


def send(client, event, campus="B"):
    return client.post(URL, json=event, headers=service_headers(client, campus))


def test_new_event_is_applied(campus_client):
    event = make_event(status="LOANED")

    response = send(campus_client, event)

    assert response.status_code == 200
    assert response.json() == {"event_id": event["event_id"], "result": "applied"}

    [row] = remote_rows(campus_client)
    assert row.campus_id == "B"
    assert str(row.copy_id) == event["copy_id"]
    assert str(row.catalogue_book_id) == event["catalogue_book_id"]
    assert row.barcode == "B-000001"
    assert row.status == "LOANED"
    assert row.version == 1
    assert event["event_id"] in {str(i) for i in inbox_ids(campus_client)}


def test_duplicate_event_is_ignored(campus_client):
    event = make_event(status="LOANED")

    first = send(campus_client, event)
    second = send(campus_client, event)

    assert first.json()["result"] == "applied"
    assert second.status_code == 200
    assert second.json()["result"] == "duplicate"
    assert len(remote_rows(campus_client)) == 1
    assert len(inbox_ids(campus_client)) == 1


def test_newer_version_replaces_older(campus_client):
    copy_id = uuid4()

    send(campus_client, make_event(copy_id=copy_id, version=1, status="LOANED"))
    response = send(
        campus_client,
        make_event(copy_id=copy_id, version=2, status="AVAILABLE"),
    )

    assert response.json()["result"] == "applied"
    [row] = remote_rows(campus_client)
    assert (row.status, row.version) == ("AVAILABLE", 2)


@pytest.mark.parametrize("old_version", [1, 3])
def test_older_or_equal_version_is_stale(campus_client, old_version):
    copy_id = uuid4()

    send(campus_client, make_event(copy_id=copy_id, version=3, status="LOANED"))
    stale = make_event(copy_id=copy_id, version=old_version, status="AVAILABLE")
    response = send(campus_client, stale)

    assert response.json()["result"] == "stale"
    [row] = remote_rows(campus_client)
    assert (row.status, row.version) == ("LOANED", 3)

    # A stale event is still remembered, so a redelivery is a duplicate.
    assert send(campus_client, stale).json()["result"] == "duplicate"


def test_out_of_order_delivery_converges(campus_client):
    copy_id = uuid4()
    events = [
        make_event(copy_id=copy_id, version=v, status=s)
        for v, s in [(1, "AVAILABLE"), (2, "LOANED"), (3, "AVAILABLE")]
    ]

    for event in (events[2], events[0], events[1], events[2]):
        send(campus_client, event)

    [row] = remote_rows(campus_client)
    assert (row.status, row.version) == ("AVAILABLE", 3)


def test_same_copy_id_from_different_campuses_kept_apart(campus_client):
    copy_id = uuid4()

    send(campus_client, make_event("B", copy_id, status="LOANED"), campus="B")
    send(campus_client, make_event("C", copy_id, status="AVAILABLE"), campus="C")

    rows = {row.campus_id: row.status for row in remote_rows(campus_client)}
    assert rows == {"B": "LOANED", "C": "AVAILABLE"}


def test_requires_authentication(campus_client):
    assert campus_client.post(URL, json=make_event()).status_code == 401


@pytest.mark.parametrize("role", ["student", "librarian", "admin"])
def test_people_cannot_call_internal_endpoint(campus_client, role):
    response = campus_client.post(
        URL,
        json=make_event(),
        headers=auth_headers(campus_client, role, campus="B"),
    )

    assert response.status_code == 403


def test_own_campus_service_token_is_rejected(campus_client):
    response = send(campus_client, make_event(source="A"), campus="A")

    assert response.status_code == 403


def test_service_token_without_campus_is_rejected(campus_client):
    token = create_access_token(
        subject=str(service_subject("B")),
        role="service",
        settings=campus_client.app.state.settings,
    )

    response = campus_client.post(
        URL,
        json=make_event(),
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403


def test_event_source_must_match_calling_campus(campus_client):
    response = send(campus_client, make_event(source="C"), campus="B")

    assert response.status_code == 403
    assert remote_rows(campus_client) == []


def test_expired_service_token_is_rejected(campus_client):
    token = create_access_token(
        subject=str(service_subject("B")),
        role="service",
        settings=campus_client.app.state.settings,
        campus="B",
        expires_delta=timedelta(seconds=-1),
    )

    response = campus_client.post(
        URL,
        json=make_event(),
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401


def test_token_signed_with_other_secret_is_rejected(campus_client):
    now = datetime.now(timezone.utc)
    token = jwt.encode(
        {
            "sub": str(service_subject("B")),
            "role": "service",
            "campus": "B",
            "type": "access",
            "iat": now,
            "exp": now + timedelta(seconds=60),
        },
        "some-other-secret-that-is-long-enough-123",
        algorithm="HS256",
    )

    response = campus_client.post(
        URL,
        json=make_event(),
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401


@pytest.mark.parametrize(
    "override",
    [
        {"event_type": "SOMETHING_ELSE"},
        {"version": 0},
        {"source_campus": "Z"},
        {"unexpected": "field"},
    ],
)
def test_malformed_events_are_rejected(campus_client, override):
    event = make_event()
    event.update(override)

    response = send(campus_client, event)

    assert response.status_code == 422
    assert remote_rows(campus_client) == []
