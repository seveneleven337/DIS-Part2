from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import select

from backend.campus.clients import PeerUnavailableError
from backend.campus.config import CampusSettings
from backend.campus.models import OutboxEvent, RemoteAvailability
from backend.campus.workers.sync_worker import backoff_delay, run_once
from campus_helpers import (
    auth_headers,
    borrow,
    insert_copy,
    outbox_rows,
    service_headers,
    use_fake_users_client,
)


T0 = datetime(2026, 3, 1, 9, 0, tzinfo=timezone.utc)


@dataclass
class FakePeers:
    down: set[str] = field(default_factory=set)
    sent: list[tuple[str, dict]] = field(default_factory=list)

    def send_event(self, campus_id, payload):
        if campus_id in self.down:
            raise PeerUnavailableError(f"campus {campus_id} is down")

        self.sent.append((campus_id, payload))


@dataclass
class InProcessPeers:
    """Delivers events to other in-memory campus apps, like the network."""

    sender: str
    clients: dict

    def send_event(self, campus_id, payload):
        client = self.clients[campus_id]
        response = client.post(
            "/api/campus/internal/events",
            json=payload,
            headers=service_headers(client, self.sender),
        )

        if response.status_code != 200:
            raise PeerUnavailableError(response.text)


def lend_one(client, barcode="A-000001"):
    use_fake_users_client(client)
    insert_copy(client, barcode=barcode)
    campus = client.app.state.settings.campus_id
    response = borrow(
        client,
        barcode,
        uuid4(),
        auth_headers(client, "librarian", campus=campus),
    )
    assert response.status_code == 201


def run(client, peers, now=T0):
    return run_once(
        client.app.state.session_factory,
        client.app.state.settings,
        peers,
        now=now,
    )


def test_pending_events_are_sent_to_each_peer(campus_client):
    lend_one(campus_client)
    peers = FakePeers()

    report = run(campus_client, peers)

    assert report.sent == 2
    assert sorted(campus for campus, _ in peers.sent) == ["B", "C"]
    assert peers.sent[0][1]["status"] == "LOANED"

    for row in outbox_rows(campus_client):
        assert row.sent_at is not None
        assert row.attempts == 1
        assert row.last_error is None


def test_sent_events_are_not_sent_again(campus_client):
    lend_one(campus_client)
    peers = FakePeers()

    run(campus_client, peers)
    report = run(campus_client, peers, now=T0 + timedelta(minutes=5))

    assert report.sent == 0
    assert len(peers.sent) == 2


def test_failed_peer_is_retried_with_backoff(campus_client):
    lend_one(campus_client)
    peers = FakePeers(down={"C"})

    first = run(campus_client, peers)

    assert (first.sent, first.failed) == (1, 1)
    failed = [r for r in outbox_rows(campus_client) if r.destination_campus == "C"]
    assert failed[0].sent_at is None
    assert failed[0].attempts == 1
    assert "down" in failed[0].last_error
    assert failed[0].next_attempt_at.replace(tzinfo=None) == (
        T0 + timedelta(seconds=2)
    ).replace(tzinfo=None)

    # Not due yet: nothing happens.
    early = run(campus_client, peers, now=T0 + timedelta(seconds=1))
    assert (early.sent, early.failed) == (0, 0)

    # Due but still down: backoff doubles.
    run(campus_client, peers, now=T0 + timedelta(seconds=2))
    row = [r for r in outbox_rows(campus_client) if r.destination_campus == "C"][0]
    assert row.attempts == 2
    assert row.next_attempt_at.replace(tzinfo=None) == (
        T0 + timedelta(seconds=2 + 4)
    ).replace(tzinfo=None)

    # Peer comes back.
    peers.down.clear()
    recovered = run(campus_client, peers, now=T0 + timedelta(seconds=6))
    assert recovered.sent == 1
    assert all(r.sent_at is not None for r in outbox_rows(campus_client))
    assert [campus for campus, _ in peers.sent].count("C") == 1


def test_after_a_failure_later_rows_for_that_peer_wait(campus_client):
    use_fake_users_client(campus_client)
    staff = auth_headers(campus_client, "librarian", campus="A")

    for number in (1, 2, 3):
        insert_copy(campus_client, barcode=f"A-00000{number}")
        borrow(campus_client, f"A-00000{number}", uuid4(), staff)

    peers = FakePeers(down={"B"})
    report = run(campus_client, peers)

    assert report.failed == 1
    assert report.deferred == 2
    assert report.sent == 3
    b_rows = [r for r in outbox_rows(campus_client) if r.destination_campus == "B"]
    assert sorted(r.attempts for r in b_rows) == [0, 0, 1]


@pytest.mark.parametrize(
    ("attempts", "seconds"),
    [(1, 2), (2, 4), (3, 8), (8, 256), (9, 300), (50, 300)],
)
def test_backoff_doubles_and_caps(attempts, seconds):
    settings = CampusSettings(retry_base_seconds=2, retry_max_seconds=300)

    assert backoff_delay(attempts, settings) == timedelta(seconds=seconds)


def test_batch_size_limits_one_pass(campus_client_factory):
    client = campus_client_factory("A", worker_batch_size=3)
    use_fake_users_client(client)
    staff = auth_headers(client, "librarian", campus="A")

    for number in (1, 2):
        insert_copy(client, barcode=f"A-00000{number}")
        borrow(client, f"A-00000{number}", uuid4(), staff)

    assert run(client, FakePeers()).sent == 3
    assert run(client, FakePeers()).sent == 1


def test_end_to_end_borrow_reaches_other_campuses(campus_client_factory):
    a, b, c = (campus_client_factory(x) for x in "ABC")
    lend_one(a)

    report = run(a, InProcessPeers("A", {"B": b, "C": c}))

    assert report.sent == 2

    for peer in (b, c):
        with peer.app.state.session_factory() as session:
            [row] = session.scalars(select(RemoteAvailability)).all()

        assert row.campus_id == "A"
        assert row.barcode == "A-000001"
        assert row.status == "LOANED"
        assert row.version == 1


def test_redelivery_after_lost_ack_is_harmless(campus_client_factory):
    """The peer applied the event but the worker never heard back, so it
    resends; the inbox makes the second delivery a no-op."""
    a, b, c = (campus_client_factory(x) for x in "ABC")
    lend_one(a)
    peers = InProcessPeers("A", {"B": b, "C": c})

    with a.app.state.session_factory() as session:
        row = session.scalars(
            select(OutboxEvent).where(OutboxEvent.destination_campus == "B")
        ).one()

    # First delivery reaches B, but the outbox row is never marked sent.
    peers.send_event("B", row.payload)

    report = run(a, peers)

    assert report.sent == 2

    with b.app.state.session_factory() as session:
        rows = session.scalars(select(RemoteAvailability)).all()

    assert len(rows) == 1
    assert rows[0].version == 1


def test_peer_urls_are_parsed():
    settings = CampusSettings(
        campus_id="A",
        peer_campus_urls=" b=http://campus-b-api:8000/ , C=http://campus-c-api:8000",
    )

    assert settings.peer_urls == {
        "B": "http://campus-b-api:8000",
        "C": "http://campus-c-api:8000",
    }


@pytest.mark.parametrize(
    "value",
    ["A=http://self:8000", "Z=http://x", "B", "B="],
)
def test_invalid_peer_urls_are_rejected(value):
    settings = CampusSettings(campus_id="A", peer_campus_urls=value)

    with pytest.raises(ValueError):
        _ = settings.peer_urls


def test_empty_peer_urls():
    assert CampusSettings(campus_id="B").peer_urls == {}
