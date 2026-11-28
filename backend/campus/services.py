"""Loan workflow steps shared by several endpoints.

These functions work inside the caller's transaction and never commit.
"""

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from backend.campus.models import CopyStatus, Loan, LoanStatus, PhysicalCopy


class LoanWorkflowError(Exception):
    """A loan workflow step cannot proceed; carries an HTTP-ish code."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def utc_now() -> datetime:
    """Current time in UTC (timezone-aware)."""
    return datetime.now(timezone.utc)


def as_utc(value: datetime) -> datetime:
    """Treat naive datetimes (SQLite drops the zone) as UTC."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)

    return value


LOCK_NOT_AVAILABLE = "55P03"  # Postgres SQLSTATE for lock_timeout


def is_lock_timeout(exc: DBAPIError) -> bool:
    """True when Postgres gave up waiting for a row lock."""
    return getattr(exc.orig, "sqlstate", None) == LOCK_NOT_AVAILABLE


def copy_busy() -> LoanWorkflowError:
    """The 409 error for a copy whose row lock isn't free."""
    return LoanWorkflowError(409, "Someone else is working on this copy right now; try again.")


def lock_copy_by_barcode(session: Session, barcode: str) -> PhysicalCopy:
    """Load a copy with ``SELECT ... FOR UPDATE`` or raise 404.

    Raises a 409 ``LoanWorkflowError`` if the lock isn't free within the
    transaction's lock_timeout.
    """
    try:
        physical_copy = session.scalar(
            select(PhysicalCopy)
            .where(PhysicalCopy.barcode == barcode)
            .with_for_update()
        )
    except DBAPIError as exc:
        if not is_lock_timeout(exc):
            raise

        session.rollback()
        raise copy_busy() from None

    if physical_copy is None:
        raise LoanWorkflowError(404, "Copy not found.")

    return physical_copy


def find_open_loan(session: Session, physical_copy: PhysicalCopy) -> Loan | None:
    """The copy's loan that hasn't been returned yet, or None."""
    return session.scalar(
        select(Loan).where(
            Loan.copy_id == physical_copy.id,
            Loan.returned_at.is_(None),
        )
    )


def close_open_loan(
    session: Session,
    physical_copy: PhysicalCopy,
    *,
    returned_at: datetime,
    returned_at_campus: str,
    copy_status_after: CopyStatus,
) -> Loan:
    """Close the copy's open loan and set the copy's new status.

    The copy row must already be locked by the caller.
    """
    loan = find_open_loan(session, physical_copy)

    if loan is None:
        raise LoanWorkflowError(409, "Copy is not on loan.")

    # Clamp to the loan start so the hand-in time can never precede it
    # (protects against clock skew between campuses).
    loan.returned_at = max(as_utc(returned_at), as_utc(loan.loaned_at))
    loan.returned_at_campus = returned_at_campus
    loan.status = LoanStatus.RETURNED
    physical_copy.status = copy_status_after

    return loan
