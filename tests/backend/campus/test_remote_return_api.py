"""Returning a copy at a campus that does not own it."""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import select

from backend.campus.models import CopyStatus, Loan, LoanStatus, PendingReturn
from backend.campus.services import as_utc
from backend.campus.workers.sync_worker import run_once
from campus_helpers import (
    InProcessPeers,
    auth_headers,
    borrow,
    get_copy_status,
    insert_copy,
    outbox_rows,
    service_headers,
    use_fake_users_client,
    use_peers,
)


@pytest.fixture
def campuses(campus_client_factory):
    """Campus A owns A-000001 and has lent it out; B and C exist too."""
    a, b, c = (campus_client_factory(x) for x in "ABC")
    clients = {"A": a, "B": b, "C": c}

    use_fake_users_client(a)
    physical_copy = insert_copy(a, barcode="A-000001")
    response = borrow(
        a,
        "A-000001",
        uuid4(),
        auth_headers(a, "librarian", campus="A"),
    )
    assert response.status_code == 201

    b_peers = InProcessPeers("B", clients)
    use_peers(b, b_peers)

    return {
        **clients,
        "copy": physical_copy,
        "b_peers": b_peers,
    }


def hand_in_at_b(campuses, barcode="A-000001"):
    b = campuses["B"]

    return b.post(
        "/api/campus/returns",
        json={"barcode": barcode},
        headers=auth_headers(b, "librarian", campus="B"),
    )


def the_loan(client) -> Loan:
    with client.app.state.session_factory() as session:
        return session.scalars(select(Loan)).one()


def pending_rows(client) -> list[PendingReturn]:
    with client.app.state.session_factory() as session:
        return list(session.scalars(select(PendingReturn)))


def test_return_at_other_campus_is_forwarded_to_owner(campuses):
    a = campuses["A"]
    before = datetime.now(timezone.utc)

    response = hand_in_at_b(campuses)

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "FORWARDED"
    assert body["owner_campus"] == "A"
    assert body["barcode"] == "A-000001"

    loan = the_loan(a)
    assert loan.status == LoanStatus.RETURNED
    assert loan.returned_at_campus == "B"
    assert as_utc(loan.returned_at) >= before
    assert as_utc(loan.returned_at) == datetime.fromisoformat(body["returned_at"])
    assert get_copy_status(a, campuses["copy"].id) == CopyStatus.IN_TRANSIT

    [pending] = pending_rows(campuses["B"])
    assert pending.delivered_at is not None
    assert str(pending.request_id) == body["request_id"]

    # The owner announces the new IN_TRANSIT status to the other campuses.
    statuses = [row.payload["status"] for row in outbox_rows(a)]
    assert statuses[-2:] == ["IN_TRANSIT", "IN_TRANSIT"]


def test_owner_down_stores_pending_return_and_worker_retries(campuses):
    a, b = campuses["A"], campuses["B"]
    campuses["b_peers"].down.add("A")

    response = hand_in_at_b(campuses)

    assert response.status_code == 202
    assert response.json()["status"] == "PENDING"
    handed_in_at = datetime.fromisoformat(response.json()["returned_at"])

    assert the_loan(a).status == LoanStatus.ACTIVE

    [pending] = pending_rows(b)
    assert pending.delivered_at is None
    assert pending.attempts == 1
    assert "unreachable" in pending.last_error
    assert pending.next_attempt_at is not None

    # Owner comes back; the worker runs much later.
    campuses["b_peers"].down.clear()
    later = handed_in_at + timedelta(hours=3)
    report = run_once(
        b.app.state.session_factory,
        b.app.state.settings,
        campuses["b_peers"],
        now=later,
    )

    assert report.returns_delivered == 1

    loan = the_loan(a)
    assert loan.status == LoanStatus.RETURNED
    # The loan keeps the real hand-in time, not the time of delivery.
    assert as_utc(loan.returned_at) == handed_in_at
    assert loan.returned_at_campus == "B"
    assert get_copy_status(a, campuses["copy"].id) == CopyStatus.IN_TRANSIT

    [pending] = pending_rows(b)
    assert pending.delivered_at is not None
    assert pending.attempts == 2


def test_worker_waits_for_backoff_before_retrying(campuses):
    b = campuses["B"]
    campuses["b_peers"].down.add("A")
    hand_in_at_b(campuses)
    campuses["b_peers"].down.clear()

    [pending] = pending_rows(b)
    too_early = as_utc(pending.next_attempt_at) - timedelta(seconds=1)

    report = run_once(
        b.app.state.session_factory,
        b.app.state.settings,
        campuses["b_peers"],
        now=too_early,
    )

    assert report.returns_delivered == 0
    assert the_loan(campuses["A"]).status == LoanStatus.ACTIVE


def test_repeated_request_id_closes_loan_only_once(campuses):
    a = campuses["A"]
    payload = {
        "request_id": str(uuid4()),
        "barcode": "A-000001",
        "returned_at": datetime.now(timezone.utc).isoformat(),
        "returned_at_campus": "B",
    }

    first = a.post(
        "/api/campus/internal/returns",
        json=payload,
        headers=service_headers(a, "B"),
    )
    first_returned_at = the_loan(a).returned_at
    events_after_first = len(outbox_rows(a))

    retry = dict(payload, returned_at=datetime.now(timezone.utc).isoformat())
    second = a.post(
        "/api/campus/internal/returns",
        json=retry,
        headers=service_headers(a, "B"),
    )

    assert first.status_code == 200
    assert first.json()["result"] == "applied"
    assert second.status_code == 200
    assert second.json()["result"] == "duplicate"
    assert the_loan(a).returned_at == first_returned_at
    assert len(outbox_rows(a)) == events_after_first


def test_second_hand_in_while_pending_is_409(campuses):
    campuses["b_peers"].down.add("A")

    first = hand_in_at_b(campuses)
    second = hand_in_at_b(campuses)

    assert first.status_code == 202
    assert second.status_code == 409
    assert len(pending_rows(campuses["B"])) == 1


def test_owner_rejection_is_reported_and_not_retried(campuses):
    a, b = campuses["A"], campuses["B"]

    assert hand_in_at_b(campuses).status_code == 200

    # The same copy handed in again: the owner has no open loan any more.
    response = hand_in_at_b(campuses)

    assert response.status_code == 409
    assert "refused" in response.json()["detail"]

    rejected = [p for p in pending_rows(b) if p.rejected_at is not None]
    assert len(rejected) == 1

    report = run_once(
        b.app.state.session_factory,
        b.app.state.settings,
        campuses["b_peers"],
        now=datetime.now(timezone.utc) + timedelta(days=1),
    )

    assert report.returns_delivered == report.returns_failed == 0
    assert the_loan(a).status == LoanStatus.RETURNED


def test_return_of_unknown_copy_at_other_campus_is_rejected(campuses):
    response = hand_in_at_b(campuses, barcode="A-999999")

    assert response.status_code == 409
    assert len(pending_rows(campuses["B"])) == 1
    assert pending_rows(campuses["B"])[0].rejected_at is not None


def test_end_to_end_owner_then_tells_everyone(campuses):
    """B forwards the return; A's worker then tells B and C it is IN_TRANSIT."""
    from backend.campus.models import RemoteAvailability

    a = campuses["A"]
    hand_in_at_b(campuses)

    run_once(
        a.app.state.session_factory,
        a.app.state.settings,
        InProcessPeers("A", {"B": campuses["B"], "C": campuses["C"]}),
    )

    for peer in (campuses["B"], campuses["C"]):
        with peer.app.state.session_factory() as session:
            row = session.scalars(select(RemoteAvailability)).one()

        assert row.status == "IN_TRANSIT"
        assert row.version == 2


# --- owner-side internal endpoint -----------------------------------------


def forwarded(barcode="A-000001", campus="B", **overrides):
    payload = {
        "request_id": str(uuid4()),
        "barcode": barcode,
        "returned_at": datetime.now(timezone.utc).isoformat(),
        "returned_at_campus": campus,
    }
    payload.update(overrides)

    return payload


def test_internal_return_requires_service_token(campuses):
    a = campuses["A"]

    no_token = a.post("/api/campus/internal/returns", json=forwarded())
    librarian = a.post(
        "/api/campus/internal/returns",
        json=forwarded(),
        headers=auth_headers(a, "librarian", campus="B"),
    )
    admin = a.post(
        "/api/campus/internal/returns",
        json=forwarded(),
        headers=auth_headers(a, "admin", campus="B"),
    )

    assert no_token.status_code == 401
    assert librarian.status_code == 403
    assert admin.status_code == 403
    assert the_loan(a).status == LoanStatus.ACTIVE


def test_internal_return_campus_must_match_caller(campuses):
    a = campuses["A"]

    response = a.post(
        "/api/campus/internal/returns",
        json=forwarded(campus="C"),
        headers=service_headers(a, "B"),
    )

    assert response.status_code == 403


def test_internal_return_for_copy_owned_elsewhere_is_422(campuses):
    a = campuses["A"]

    response = a.post(
        "/api/campus/internal/returns",
        json=forwarded(barcode="C-000001"),
        headers=service_headers(a, "B"),
    )

    assert response.status_code == 422


def test_internal_return_for_unknown_copy_is_404(campuses):
    a = campuses["A"]

    response = a.post(
        "/api/campus/internal/returns",
        json=forwarded(barcode="A-777777"),
        headers=service_headers(a, "B"),
    )

    assert response.status_code == 404


def test_internal_return_for_copy_not_on_loan_is_409(campuses):
    a = campuses["A"]
    insert_copy(a, barcode="A-000002")

    response = a.post(
        "/api/campus/internal/returns",
        json=forwarded(barcode="A-000002"),
        headers=service_headers(a, "B"),
    )

    assert response.status_code == 409
