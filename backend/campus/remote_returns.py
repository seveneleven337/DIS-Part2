"""Reporting returns of other campuses' copies to their owners."""

from datetime import datetime
from typing import Literal, Protocol

from sqlalchemy.orm import Session

from backend.campus.clients import PeerRejectedError, PeerUnavailableError
from backend.campus.config import CampusSettings
from backend.campus.models import PendingReturn
from backend.campus.retry import backoff_delay
from backend.campus.services import as_utc


MAX_ERROR_LENGTH = 1000

ForwardOutcome = Literal["delivered", "failed", "rejected"]


class ReturnForwarder(Protocol):
    """Anything that can forward a return to the owning campus."""

    def forward_return(self, campus_id: str, payload: dict) -> object: ...


def forwarded_return_payload(
    pending: PendingReturn,
    receiving_campus: str,
) -> dict:
    """Body of POST /internal/returns for a pending return."""
    return {
        "request_id": str(pending.request_id),
        "barcode": pending.barcode,
        "returned_at": as_utc(pending.returned_at).isoformat(),
        "returned_at_campus": receiving_campus,
    }


def forward_pending_return(
    session: Session,
    pending: PendingReturn,
    peers: ReturnForwarder,
    settings: CampusSettings,
    now: datetime,
) -> ForwardOutcome:
    """Send one pending return to its owner and record the outcome.

    The caller must have committed, so no transaction is open during the
    network call.
    """
    if session.in_transaction():
        raise RuntimeError("Commit before contacting another campus.")

    payload = forwarded_return_payload(pending, settings.campus_id)
    outcome: ForwardOutcome
    error_message: str | None = None

    try:
        peers.forward_return(pending.owner_campus, payload)
        outcome = "delivered"
    except PeerUnavailableError as exc:
        outcome = "failed"
        error_message = str(exc)
    except PeerRejectedError as exc:
        outcome = "rejected"
        error_message = f"{exc.status_code}: {exc.detail}"

    pending.attempts += 1
    pending.last_error = (
        error_message[:MAX_ERROR_LENGTH] if error_message else None
    )

    if outcome == "delivered":
        pending.delivered_at = now
    elif outcome == "rejected":
        pending.rejected_at = now
    else:
        pending.next_attempt_at = now + backoff_delay(pending.attempts, settings)

    session.add(pending)
    session.commit()

    return outcome
