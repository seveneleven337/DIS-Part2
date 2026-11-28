"""Permanent copy transfers between campuses with two-phase commit.

The campus that owns the copy is the coordinator. A transfer goes like this
(Part 1, 7.2):

1. The owner writes a ``copy_transfers`` row (state PREPARING) and commits
   it, so a crash later still leaves a record to recover from.
2. Prepare, owner side: lock the copy row, check it is AVAILABLE, mark it
   TRANSFERRED and ``PREPARE TRANSACTION``.
3. Prepare, destination side: the owner asks the destination over HTTP.
   It inserts the copy with its own barcode and prepares too. Its answer
   is the vote.
4. Decision: both voted yes -> state COMMITTING, committed on its own. That
   commit is the point of no return. Otherwise -> ABORTING.
5. Finish: COMMIT (or ROLLBACK) PREPARED on the owner, then tell the
   destination. Once both are done the state is DONE (or ABORTED).

If anything stops half way, ``recover_transfers`` (run by the sync worker)
picks it up: PREPARING past the timeout is aborted, and COMMITTING or
ABORTING is retried until both campuses have finished. A destination left
with a prepared half asks the owner what was decided.
"""

import logging
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Protocol
from uuid import UUID, uuid4

from sqlalchemy import Engine, select
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from backend.campus.barcodes import next_barcode
from backend.campus.clients import PeerRejectedError, PeerUnavailableError
from backend.campus.config import CampusSettings
from backend.campus.events import record_availability_change
from backend.campus.models import (
    CopyStatus,
    CopyTransfer,
    IncomingTransfer,
    PhysicalCopy,
    TransferState,
)
from backend.campus.services import (
    LoanWorkflowError,
    as_utc,
    find_open_loan,
    lock_copy_by_barcode,
    utc_now,
)
from backend.campus.two_phase import (
    TwoPhase,
    destination_gid,
    parse_destination_gid,
    source_gid,
)


logger = logging.getLogger(__name__)

OPEN_STATES = (TransferState.PREPARING, TransferState.COMMITTING, TransferState.ABORTING)


class TransferPeers(Protocol):
    """The peer calls a transfer needs (``PeerCampusClient`` or a test fake)."""

    def prepare_transfer(self, campus_id: str, transfer_id: UUID, payload: dict) -> dict: ...

    def commit_transfer(self, campus_id: str, transfer_id: UUID) -> dict: ...

    def rollback_transfer(self, campus_id: str, transfer_id: UUID) -> dict: ...

    def transfer_status(self, campus_id: str, transfer_id: UUID) -> dict: ...


@dataclass
class TransferContext:
    """Everything the transfer steps need, gathered once per request or pass."""

    settings: CampusSettings
    engine: Engine
    session_factory: sessionmaker[Session]
    two_phase: TwoPhase
    peers: TransferPeers


# ---------------------------------------------------------------------------
# Coordinator (owning campus)
# ---------------------------------------------------------------------------


def start_transfer(
    ctx: TransferContext,
    barcode: str,
    destination_campus: str,
    requested_by: UUID,
) -> CopyTransfer:
    """Run a whole transfer of the copy ``barcode`` to ``destination_campus``.

    Returns the transfer row in its final or in-progress state: DONE,
    ABORTED, or COMMITTING/ABORTING when the destination could not be told
    yet (recovery finishes it). Raises ``LoanWorkflowError`` when the
    transfer can't start at all (unknown copy, not available, same campus).
    """
    if destination_campus == ctx.settings.campus_id:
        raise LoanWorkflowError(422, "The copy is already at this campus.")

    transfer = _log_new_transfer(ctx, barcode, destination_campus, requested_by)

    try:
        _prepare_source(ctx, transfer)
    except LoanWorkflowError as exc:
        _set_state(ctx, transfer.id, TransferState.ABORTED, exc.detail)
        raise

    try:
        vote = ctx.peers.prepare_transfer(
            destination_campus,
            transfer.id,
            _prepare_payload(ctx, transfer),
        )
    except (PeerRejectedError, PeerUnavailableError) as exc:
        # A lost answer may still have left the destination prepared, so the
        # abort also tells the destination to roll back.
        _set_state(ctx, transfer.id, TransferState.ABORTING, f"Destination said no: {exc}")
    else:
        _set_state(
            ctx,
            transfer.id,
            TransferState.COMMITTING,
            None,
            destination_barcode=vote.get("barcode"),
        )

    return finish_transfer(ctx, transfer.id)


def _log_new_transfer(
    ctx: TransferContext,
    barcode: str,
    destination_campus: str,
    requested_by: UUID,
) -> CopyTransfer:
    """Check the copy and commit a PREPARING row (step 1).

    The insert takes a key-share lock on the copy (foreign key), so it gets
    the same lock timeout as the prepare step.
    """
    try:
        return _insert_transfer_row(ctx, barcode, destination_campus, requested_by)
    except DBAPIError as exc:
        raise LoanWorkflowError(409, f"The copy is busy, try again ({exc.orig}).") from None


def _insert_transfer_row(
    ctx: TransferContext,
    barcode: str,
    destination_campus: str,
    requested_by: UUID,
) -> CopyTransfer:
    with ctx.session_factory() as session:
        ctx.two_phase.start(session)
        physical_copy = session.scalar(
            select(PhysicalCopy).where(PhysicalCopy.barcode == barcode)
        )

        if physical_copy is None:
            raise LoanWorkflowError(404, "Copy not found.")

        if physical_copy.status != CopyStatus.AVAILABLE:
            raise LoanWorkflowError(
                409,
                f"Only an available copy can be transferred "
                f"(this one is {CopyStatus(physical_copy.status).value}).",
            )

        busy = session.scalar(
            select(CopyTransfer.id).where(
                CopyTransfer.copy_id == physical_copy.id,
                CopyTransfer.state.in_(OPEN_STATES),
            )
        )

        if busy is not None:
            raise LoanWorkflowError(409, "This copy is already being transferred.")

        transfer = CopyTransfer(
            id=uuid4(),
            copy_id=physical_copy.id,
            source_barcode=physical_copy.barcode,
            destination_campus=destination_campus,
            state=TransferState.PREPARING,
            requested_by=requested_by,
        )
        session.add(transfer)
        session.commit()
        session.refresh(transfer)
        session.expunge(transfer)

    return transfer


def _prepare_source(ctx: TransferContext, transfer: CopyTransfer) -> None:
    """Lock the copy, mark it TRANSFERRED and prepare (step 2)."""
    session = ctx.session_factory()

    try:
        ctx.two_phase.start(session)
        physical_copy = lock_copy_by_barcode(session, transfer.source_barcode)

        if physical_copy.status != CopyStatus.AVAILABLE or find_open_loan(session, physical_copy):
            raise LoanWorkflowError(409, "The copy stopped being available.")

        physical_copy.status = CopyStatus.TRANSFERRED
        record_availability_change(session, physical_copy, ctx.settings.campus_id)
    except DBAPIError as exc:
        session.rollback()
        session.close()
        # Usually lock_timeout: someone else holds the copy row.
        raise LoanWorkflowError(409, f"The copy is busy, try again ({exc.orig}).") from None
    except LoanWorkflowError:
        session.rollback()
        session.close()
        raise

    try:
        ctx.two_phase.prepare(session, source_gid(transfer.id))
    except DBAPIError as exc:
        raise LoanWorkflowError(409, f"Could not prepare the transfer ({exc.orig}).") from None


def _prepare_payload(ctx: TransferContext, transfer: CopyTransfer) -> dict[str, Any]:
    with ctx.session_factory() as session:
        physical_copy = session.get(PhysicalCopy, transfer.copy_id)

        return {
            "source_barcode": transfer.source_barcode,
            "catalogue_book_id": str(physical_copy.catalogue_book_id),
            "acquired_at": (
                physical_copy.acquired_at.isoformat() if physical_copy.acquired_at else None
            ),
        }


def finish_transfer(ctx: TransferContext, transfer_id: UUID) -> CopyTransfer:
    """Carry out the recorded decision on both campuses (step 5).

    Safe to call again and again: each command is a no-op once done.
    PREPARING is only passed in by recovery and is turned into ABORTING.
    """
    transfer = _load(ctx, transfer_id)

    if transfer.state == TransferState.PREPARING:
        transfer = _set_state(ctx, transfer_id, TransferState.ABORTING, "Timed out before a decision.")

    if transfer.state == TransferState.COMMITTING:
        ctx.two_phase.commit(ctx.engine, source_gid(transfer_id))
        _tell_destination(ctx, transfer, ctx.peers.commit_transfer, TransferState.DONE)

    elif transfer.state == TransferState.ABORTING:
        ctx.two_phase.rollback(ctx.engine, source_gid(transfer_id))
        _tell_destination(ctx, transfer, ctx.peers.rollback_transfer, TransferState.ABORTED)

    return _load(ctx, transfer_id)


def _tell_destination(ctx, transfer: CopyTransfer, call, final_state: TransferState) -> None:
    try:
        call(transfer.destination_campus, transfer.id)
    except PeerUnavailableError as exc:
        logger.warning("Transfer %s: destination unreachable, will retry: %s", transfer.id, exc)
        _set_state(ctx, transfer.id, transfer.state, f"Destination unreachable: {exc}")
        return
    except PeerRejectedError as exc:
        # The destination can't do what was decided. Should not happen; a
        # person has to look at it, so it stays open and is logged loudly.
        logger.error("Transfer %s: destination refused %s: %s", transfer.id, final_state, exc)
        _set_state(ctx, transfer.id, transfer.state, f"Destination refused: {exc.detail}")
        return

    _set_state(ctx, transfer.id, final_state, transfer.last_error)


def _load(ctx: TransferContext, transfer_id: UUID) -> CopyTransfer:
    with ctx.session_factory() as session:
        transfer = session.get(CopyTransfer, transfer_id)
        session.expunge(transfer)

    return transfer


def _set_state(
    ctx: TransferContext,
    transfer_id: UUID,
    state: TransferState,
    error: str | None,
    destination_barcode: str | None = None,
) -> CopyTransfer:
    """Commit a new state on its own; this is the coordinator's decision log."""
    with ctx.session_factory() as session:
        transfer = session.get(CopyTransfer, transfer_id)
        transfer.state = state
        transfer.last_error = error

        if destination_barcode is not None:
            transfer.destination_barcode = destination_barcode

        transfer.updated_at = utc_now()
        session.commit()
        session.refresh(transfer)
        session.expunge(transfer)

    return transfer


# ---------------------------------------------------------------------------
# Participant (destination campus)
# ---------------------------------------------------------------------------


def prepare_incoming(
    ctx: TransferContext,
    transfer_id: UUID,
    source_campus: str,
    source_barcode: str,
    catalogue_book_id: UUID,
    acquired_at: date | None,
) -> dict[str, Any]:
    """Insert the arriving copy and prepare. Returns the vote (the new barcode).

    Raises ``LoanWorkflowError`` (409) to vote no.
    """
    with ctx.session_factory() as session:
        if session.get(IncomingTransfer, transfer_id) is not None:
            raise LoanWorkflowError(409, "This transfer was already received.")

    if destination_gid(transfer_id, source_campus) in ctx.two_phase.pending(ctx.engine):
        raise LoanWorkflowError(409, "This transfer is already prepared here.")

    session = ctx.session_factory()

    try:
        ctx.two_phase.start(session)
        physical_copy = PhysicalCopy(
            id=uuid4(),
            catalogue_book_id=catalogue_book_id,
            barcode=next_barcode(session, ctx.settings.campus_id),
            acquired_at=acquired_at,
            status=CopyStatus.AVAILABLE,
        )
        session.add(physical_copy)
        session.add(
            IncomingTransfer(
                transfer_id=transfer_id,
                source_campus=source_campus,
                source_barcode=source_barcode,
                copy_id=physical_copy.id,
                copy=physical_copy,
            )
        )
        record_availability_change(session, physical_copy, ctx.settings.campus_id)
        vote = {
            "transfer_id": str(transfer_id),
            "barcode": physical_copy.barcode,
            "copy_id": str(physical_copy.id),
        }
    except (IntegrityError, DBAPIError) as exc:
        session.rollback()
        session.close()
        raise LoanWorkflowError(409, f"Could not prepare the copy here ({exc.orig}).") from None

    try:
        # The insert happens here (flush), so a clash shows up now as a no vote.
        ctx.two_phase.prepare(session, destination_gid(transfer_id, source_campus))
    except DBAPIError as exc:
        raise LoanWorkflowError(409, f"Could not prepare the copy here ({exc.orig}).") from None

    return vote


def commit_incoming(ctx: TransferContext, transfer_id: UUID, source_campus: str) -> str:
    """COMMIT PREPARED the destination half. Returns "committed" or "already"."""
    if ctx.two_phase.commit(ctx.engine, destination_gid(transfer_id, source_campus)):
        return "committed"

    if _received(ctx, transfer_id):
        return "already"

    raise LoanWorkflowError(409, "Nothing prepared for this transfer.")


def rollback_incoming(ctx: TransferContext, transfer_id: UUID, source_campus: str) -> str:
    """ROLLBACK PREPARED the destination half. Returns "rolled_back" or "nothing"."""
    if ctx.two_phase.rollback(ctx.engine, destination_gid(transfer_id, source_campus)):
        return "rolled_back"

    if _received(ctx, transfer_id):
        raise LoanWorkflowError(409, "This transfer is already committed here.")

    return "nothing"


def _received(ctx: TransferContext, transfer_id: UUID) -> bool:
    with ctx.session_factory() as session:
        return session.get(IncomingTransfer, transfer_id) is not None


# ---------------------------------------------------------------------------
# Recovery (sync worker)
# ---------------------------------------------------------------------------


@dataclass
class RecoveryReport:
    """Counts from one recovery pass."""

    finished: int = 0
    still_open: int = 0
    resolved_incoming: int = 0


def recover_transfers(ctx: TransferContext, now: datetime | None = None) -> RecoveryReport:
    """Finish transfers left half done by a crash or an unreachable campus.

    Input: the context; ``now`` for tests. Output: counts of what changed.
    """
    now = now or utc_now()
    timeout = timedelta(seconds=ctx.settings.transfer_timeout_seconds)
    report = RecoveryReport()

    with ctx.session_factory() as session:
        open_transfers = session.execute(
            select(CopyTransfer.id, CopyTransfer.state, CopyTransfer.created_at).where(
                CopyTransfer.state.in_(OPEN_STATES)
            )
        ).all()

    for transfer_id, state, created_at in open_transfers:
        # A PREPARING transfer may still be running in the API right now.
        if state == TransferState.PREPARING and now - as_utc(created_at) < timeout:
            continue

        transfer = finish_transfer(ctx, transfer_id)

        if transfer.state in OPEN_STATES:
            report.still_open += 1
        else:
            report.finished += 1

    for gid, prepared_at in ctx.two_phase.pending(ctx.engine).items():
        parsed = parse_destination_gid(gid)

        if parsed is None or now - as_utc(prepared_at) < timeout:
            continue

        if _resolve_incoming(ctx, *parsed):
            report.resolved_incoming += 1

    return report


def _resolve_incoming(ctx: TransferContext, transfer_id: UUID, source_campus: str) -> bool:
    """Ask the owner what it decided about a half still prepared here."""
    try:
        answer = ctx.peers.transfer_status(source_campus, transfer_id)
    except PeerUnavailableError:
        return False  # 2PC blocks here by design: keep waiting for the owner.
    except PeerRejectedError:
        answer = {"state": None}  # The owner never logged it, so it never committed.

    state = answer.get("state")

    if state in (TransferState.COMMITTING.value, TransferState.DONE.value):
        commit_incoming(ctx, transfer_id, source_campus)
        return True

    if state in (None, TransferState.ABORTING.value, TransferState.ABORTED.value):
        rollback_incoming(ctx, transfer_id, source_campus)
        return True

    return False  # Still PREPARING at the owner; its own recovery will decide.
