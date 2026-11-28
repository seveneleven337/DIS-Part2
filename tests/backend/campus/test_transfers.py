"""2PC copy transfers between campuses (logic, with a fake for PREPARE TRANSACTION)."""

from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import select

from backend.campus.models import (
    CopyStatus,
    CopyTransfer,
    IncomingTransfer,
    PhysicalCopy,
    TransferState,
)
from backend.campus.clients import PeerRejectedError
from backend.campus.services import utc_now
from backend.campus.transfers import (
    TransferContext,
    _log_new_transfer,
    _prepare_payload,
    _prepare_source,
    _set_state,
    recover_transfers,
)
from campus_helpers import (
    InProcessPeers,
    auth_headers,
    borrow,
    insert_copy,
    service_headers,
    use_fake_users_client,
    use_peers,
)
from fake_two_phase import FakeTwoPhase


URL = "/api/campus/transfers"


@pytest.fixture
def campuses(campus_client_factory):
    """Three campuses sharing one fake 2PC store, wired to each other."""
    clients = {campus: campus_client_factory(campus) for campus in "ABC"}
    two_phase = FakeTwoPhase()
    peers = {}

    for campus, client in clients.items():
        client.app.state.two_phase = two_phase
        peers[campus] = InProcessPeers(campus, clients)
        use_peers(client, peers[campus])

    return {**clients, "two_phase": two_phase, "peers": peers}


def admin(client):
    return auth_headers(client, "admin")


def transfer(client, barcode, destination="B", headers=None):
    return client.post(
        URL,
        json={"barcode": barcode, "destination_campus": destination},
        headers=headers or admin(client),
    )


def context(campuses, campus):
    client = campuses[campus]
    state = client.app.state

    return TransferContext(
        settings=state.settings,
        engine=state.engine,
        session_factory=state.session_factory,
        two_phase=campuses["two_phase"],
        peers=campuses["peers"][campus],
    )


def copies(client):
    with client.app.state.session_factory() as session:
        return session.scalars(select(PhysicalCopy).order_by(PhysicalCopy.barcode)).all()


def status_of(client, barcode):
    with client.app.state.session_factory() as session:
        return session.scalar(
            select(PhysicalCopy.status).where(PhysicalCopy.barcode == barcode)
        )


def the_transfer(client):
    with client.app.state.session_factory() as session:
        return session.scalars(select(CopyTransfer)).one()


def later(seconds=31):
    return utc_now() + timedelta(seconds=seconds)


def test_transfer_moves_copy_to_destination(campuses):
    a, b = campuses["A"], campuses["B"]
    original = insert_copy(a, barcode="A-000001")

    response = transfer(a, "A-000001")

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["state"] == "DONE"
    assert body["destination_barcode"].startswith("B-")

    assert status_of(a, "A-000001") == CopyStatus.TRANSFERRED

    [arrived] = copies(b)
    assert arrived.barcode == body["destination_barcode"]
    assert arrived.catalogue_book_id == original.catalogue_book_id
    assert arrived.status == CopyStatus.AVAILABLE

    with b.app.state.session_factory() as session:
        incoming = session.get(IncomingTransfer, the_transfer(a).id)

    assert incoming.source_campus == "A"
    assert incoming.source_barcode == "A-000001"

    assert campuses["two_phase"].prepared == {}


@pytest.mark.parametrize("role", ["student", "librarian"])
def test_only_admins_can_transfer(campuses, role):
    a = campuses["A"]
    insert_copy(a, barcode="A-000001")

    response = transfer(a, "A-000001", headers=auth_headers(a, role, campus="A"))

    assert response.status_code == 403
    assert status_of(a, "A-000001") == CopyStatus.AVAILABLE


def test_copy_on_loan_cannot_be_transferred(campuses):
    a = campuses["A"]
    use_fake_users_client(a)
    insert_copy(a, barcode="A-000001")
    assert borrow(a, "A-000001", uuid4(), auth_headers(a, "librarian", campus="A")).status_code == 201

    response = transfer(a, "A-000001")

    assert response.status_code == 409
    assert status_of(a, "A-000001") == CopyStatus.LOANED
    assert copies(campuses["B"]) == []


def test_transfer_to_own_campus_is_rejected(campuses):
    a = campuses["A"]
    insert_copy(a, barcode="A-000001")

    assert transfer(a, "A-000001", destination="A").status_code == 422


def test_unknown_copy_is_404(campuses):
    assert transfer(campuses["A"], "A-999999").status_code == 404


def test_destination_down_rolls_back_the_owner(campuses):
    a, b = campuses["A"], campuses["B"]
    insert_copy(a, barcode="A-000001")
    campuses["peers"]["A"].down.add("B")

    response = transfer(a, "A-000001")

    assert response.status_code == 409
    assert response.json()["detail"]["state"] == "ABORTING"
    assert status_of(a, "A-000001") == CopyStatus.AVAILABLE
    assert copies(b) == []
    assert campuses["two_phase"].prepared == {}

    # Once B is back, recovery tells it to roll back and closes the transfer.
    campuses["peers"]["A"].down.clear()
    recover_transfers(context(campuses, "A"))

    assert the_transfer(a).state == TransferState.ABORTED


def test_destination_voting_no_aborts_both(campuses, monkeypatch):
    a, b = campuses["A"], campuses["B"]
    insert_copy(a, barcode="A-000001")

    def vote_no(*_args):
        raise PeerRejectedError(409, "no room")

    monkeypatch.setattr(campuses["peers"]["A"], "prepare_transfer", vote_no)

    response = transfer(a, "A-000001")

    assert response.status_code == 409
    assert response.json()["detail"]["state"] == "ABORTED"
    assert status_of(a, "A-000001") == CopyStatus.AVAILABLE
    assert copies(b) == []


def test_lost_commit_message_is_finished_by_recovery(campuses, monkeypatch):
    a, b = campuses["A"], campuses["B"]
    insert_copy(a, barcode="A-000001")
    peers = campuses["peers"]["A"]
    real_prepare = peers.prepare_transfer

    def prepare_then_go_down(*args):
        vote = real_prepare(*args)
        peers.down.add("B")
        return vote

    monkeypatch.setattr(peers, "prepare_transfer", prepare_then_go_down)

    response = transfer(a, "A-000001")

    # Committed at the owner, but B hasn't heard yet.
    assert response.status_code == 202
    assert response.json()["state"] == "COMMITTING"
    assert status_of(a, "A-000001") == CopyStatus.TRANSFERRED
    assert copies(b) == []

    peers.down.clear()
    report = recover_transfers(context(campuses, "A"))

    assert report.finished == 1
    assert the_transfer(a).state == TransferState.DONE
    assert [c.status for c in copies(b)] == [CopyStatus.AVAILABLE]


def test_owner_crash_before_decision_is_aborted_after_timeout(campuses):
    a = campuses["A"]
    insert_copy(a, barcode="A-000001")
    ctx = context(campuses, "A")

    # The owner prepared its half and then "crashed".
    row = _log_new_transfer(ctx, "A-000001", "B", uuid4())
    _prepare_source(ctx, row)

    assert recover_transfers(ctx).finished == 0  # too early to give up
    assert the_transfer(a).state == TransferState.PREPARING

    recover_transfers(ctx, now=later())

    assert the_transfer(a).state == TransferState.ABORTED
    assert status_of(a, "A-000001") == CopyStatus.AVAILABLE
    assert campuses["two_phase"].prepared == {}


def test_destination_waits_while_owner_undecided_then_rolls_back(campuses):
    a, b = campuses["A"], campuses["B"]
    insert_copy(a, barcode="A-000001")
    ctx_a = context(campuses, "A")
    ctx_b = context(campuses, "B")

    row = _log_new_transfer(ctx_a, "A-000001", "B", uuid4())
    _prepare_source(ctx_a, row)
    ctx_a.peers.prepare_transfer("B", row.id, _prepare_payload(ctx_a, row))

    # B asks A, A is still PREPARING, so B keeps its half.
    assert recover_transfers(ctx_b, now=later()).resolved_incoming == 0
    assert len(campuses["two_phase"].pending(b.app.state.engine)) == 1

    # A's own recovery aborts and tells B.
    recover_transfers(ctx_a, now=later())

    assert the_transfer(a).state == TransferState.ABORTED
    assert campuses["two_phase"].prepared == {}
    assert copies(b) == []


def test_destination_commits_when_owner_decided_commit(campuses):
    a, b = campuses["A"], campuses["B"]
    insert_copy(a, barcode="A-000001")
    ctx_a = context(campuses, "A")
    ctx_b = context(campuses, "B")

    row = _log_new_transfer(ctx_a, "A-000001", "B", uuid4())
    _prepare_source(ctx_a, row)
    vote = ctx_a.peers.prepare_transfer("B", row.id, _prepare_payload(ctx_a, row))
    # The decision is logged, then the owner "crashes" before finishing.
    _set_state(ctx_a, row.id, TransferState.COMMITTING, None, vote["barcode"])

    assert recover_transfers(ctx_b, now=later()).resolved_incoming == 1
    assert [c.barcode for c in copies(b)] == [vote["barcode"]]

    recover_transfers(ctx_a)

    assert the_transfer(a).state == TransferState.DONE
    assert status_of(a, "A-000001") == CopyStatus.TRANSFERRED
    assert campuses["two_phase"].prepared == {}


def test_copy_in_an_open_transfer_cannot_start_another(campuses):
    a = campuses["A"]
    insert_copy(a, barcode="A-000001")
    ctx = context(campuses, "A")
    _log_new_transfer(ctx, "A-000001", "B", uuid4())

    assert transfer(a, "A-000001", destination="C").status_code == 409


def test_transferred_copy_leaves_availability_and_cannot_be_edited(campuses):
    a = campuses["A"]
    original = insert_copy(a, barcode="A-000001")
    assert transfer(a, "A-000001").status_code == 201

    availability = a.get(
        f"/api/campus/availability/{original.catalogue_book_id}",
        headers=auth_headers(a, "student"),
    ).json()
    own = next(c for c in availability["campuses"] if c["campus_id"] == "A")

    assert own["total"] == 0

    patch = a.patch(
        f"/api/campus/copies/{original.id}",
        json={"shelf_location": "X"},
        headers=auth_headers(a, "librarian", campus="A"),
    )

    assert patch.status_code == 409


def test_transferred_status_cannot_be_set_by_hand(campuses):
    a = campuses["A"]
    original = insert_copy(a, barcode="A-000001")

    patch = a.patch(
        f"/api/campus/copies/{original.id}",
        json={"status": "TRANSFERRED"},
        headers=auth_headers(a, "librarian", campus="A"),
    )

    assert patch.status_code == 422


@pytest.mark.parametrize("path", ["prepare", "commit", "rollback"])
def test_internal_transfer_endpoints_need_a_peer_service_token(campuses, path):
    b = campuses["B"]
    url = f"/api/campus/internal/transfers/{uuid4()}/{path}"
    body = {"source_barcode": "A-000001", "catalogue_book_id": str(uuid4())} if path == "prepare" else {}

    assert b.post(url, json=body, headers=auth_headers(b, "admin", campus="A")).status_code == 403
    assert b.post(url, json=body, headers=service_headers(b, "B")).status_code == 403


def test_status_is_only_shown_to_the_destination(campuses):
    a = campuses["A"]
    insert_copy(a, barcode="A-000001")
    transfer(a, "A-000001", destination="B")
    transfer_id = the_transfer(a).id
    url = f"/api/campus/internal/transfers/{transfer_id}"

    assert a.get(url, headers=service_headers(a, "B")).json()["state"] == "DONE"
    assert a.get(url, headers=service_headers(a, "C")).status_code == 404


def test_commit_and_rollback_are_idempotent_at_destination(campuses):
    a, b = campuses["A"], campuses["B"]
    insert_copy(a, barcode="A-000001")
    transfer(a, "A-000001")
    transfer_id = the_transfer(a).id
    base = f"/api/campus/internal/transfers/{transfer_id}"

    again = b.post(f"{base}/commit", json={}, headers=service_headers(b, "A"))
    assert again.json()["result"] == "already"

    # Rolling back a committed transfer is refused, not silently ignored.
    assert b.post(f"{base}/rollback", json={}, headers=service_headers(b, "A")).status_code == 409

    unknown = b.post(
        f"/api/campus/internal/transfers/{uuid4()}/rollback",
        json={},
        headers=service_headers(b, "A"),
    )
    assert unknown.json()["result"] == "nothing"
