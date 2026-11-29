"""Endpoints that only other campus services call.

Callers authenticate with a short-lived service token (role ``service``)
whose ``campus`` claim names the sending campus.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from library_backend.database import get_db_session
from library_backend.security.permissions import Permission, Role
from library_backend.security.token_dependencies import (
    TokenPrincipal,
    require_token_permission,
)

from backend.campus.barcodes import owning_campus_of
from backend.campus.config import CampusSettings
from backend.campus.dependencies import get_campus_settings_from_request
from backend.campus.events import record_availability_change
from backend.campus.models import CopyStatus, InboxEvent, RemoteAvailability
from backend.campus.schemas import (
    AvailabilityChangedEvent,
    EventReceipt,
    ForwardedReturn,
    ForwardedReturnReceipt,
)
from backend.campus.services import (
    LoanWorkflowError,
    close_open_loan,
    lock_copy_by_barcode,
)


internal_router = APIRouter(prefix="/internal", tags=["Campus internal"])

RETURN_FORWARDED = "RETURN_FORWARDED"

# A concurrent insert of the same inbox id or remote row makes the commit
# fail once; the second pass then sees the committed row.
APPLY_ATTEMPTS = 2


def require_peer_service(
    principal: TokenPrincipal = Depends(
        require_token_permission(Permission.INTERNAL_SYNC)
    ),
    settings: CampusSettings = Depends(get_campus_settings_from_request),
) -> TokenPrincipal:
    """Allow only service tokens issued for another campus.

    Admins hold every permission, including internal:sync, so the role is
    checked too: a person must never be able to post sync events.
    """
    if principal.role != Role.SERVICE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Internal endpoints are for campus services only.",
        )

    if principal.campus is None or principal.campus == settings.campus_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Internal endpoints are for other campuses only.",
        )

    return principal


def _apply_availability(
    session: Session,
    event: AvailabilityChangedEvent,
) -> str:
    if session.get(InboxEvent, event.event_id) is not None:
        return "duplicate"

    session.add(
        InboxEvent(
            event_id=event.event_id,
            event_type=event.event_type,
            source_campus=event.source_campus,
        )
    )

    current = session.scalar(
        select(RemoteAvailability)
        .where(
            RemoteAvailability.campus_id == event.source_campus,
            RemoteAvailability.copy_id == event.copy_id,
        )
        .with_for_update()
    )

    if current is None:
        session.add(
            RemoteAvailability(
                campus_id=event.source_campus,
                copy_id=event.copy_id,
                catalogue_book_id=event.catalogue_book_id,
                barcode=event.barcode,
                status=event.status,
                version=event.version,
            )
        )
        return "applied"

    if event.version <= current.version:
        return "stale"

    current.catalogue_book_id = event.catalogue_book_id
    current.barcode = event.barcode
    current.status = event.status
    current.version = event.version

    return "applied"


@internal_router.post("/events", response_model=EventReceipt)
def receive_event(
    event: AvailabilityChangedEvent,
    principal: TokenPrincipal = Depends(require_peer_service),
    session: Session = Depends(get_db_session),
) -> EventReceipt:
    """Apply an availability event from another campus, at most once."""
    if event.source_campus != principal.campus:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Event source does not match the calling campus.",
        )

    for attempt in range(1, APPLY_ATTEMPTS + 1):
        result = _apply_availability(session, event)

        try:
            session.commit()
            return EventReceipt(event_id=event.event_id, result=result)
        except IntegrityError:
            session.rollback()

            if attempt == APPLY_ATTEMPTS:
                raise


@internal_router.post("/returns", response_model=ForwardedReturnReceipt)
def receive_forwarded_return(
    payload: ForwardedReturn,
    principal: TokenPrincipal = Depends(require_peer_service),
    settings: CampusSettings = Depends(get_campus_settings_from_request),
    session: Session = Depends(get_db_session),
) -> ForwardedReturnReceipt:
    """Close a loan for a copy that was handed in at another campus.

    The loan keeps the real hand-in time and campus, and the copy becomes
    IN_TRANSIT until it is back on the shelf here. The request id is kept
    in the inbox, so a retried request never closes a loan twice.
    """
    if payload.returned_at_campus != principal.campus:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Return campus does not match the calling campus.",
        )

    if owning_campus_of(payload.barcode) != settings.campus_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="This campus does not own that copy.",
        )

    duplicate = ForwardedReturnReceipt(
        request_id=payload.request_id,
        result="duplicate",
    )

    try:
        # Lock first, then check the inbox: a concurrent retry waits on the
        # lock and then sees the first request's committed inbox row.
        physical_copy = lock_copy_by_barcode(session, payload.barcode)

        if session.get(InboxEvent, payload.request_id) is not None:
            session.rollback()
            return duplicate

        close_open_loan(
            session,
            physical_copy,
            returned_at=payload.returned_at,
            returned_at_campus=payload.returned_at_campus,
            copy_status_after=CopyStatus.IN_TRANSIT,
        )
    except LoanWorkflowError as exc:
        session.rollback()
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.detail,
        ) from None

    record_availability_change(session, physical_copy, settings.campus_id)
    session.add(
        InboxEvent(
            event_id=payload.request_id,
            event_type=RETURN_FORWARDED,
            source_campus=payload.returned_at_campus,
        )
    )

    try:
        session.commit()
    except IntegrityError:
        # A concurrent retry with the same request id got there first.
        session.rollback()
        return duplicate

    return ForwardedReturnReceipt(request_id=payload.request_id, result="applied")
