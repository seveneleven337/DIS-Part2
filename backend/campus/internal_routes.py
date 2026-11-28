"""Endpoints that only other campus services call.

Callers authenticate with a short-lived service token (role ``service``)
whose ``campus`` claim names the sending campus.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from library_backend.database import get_db_session
from library_backend.security.permissions import Permission
from library_backend.security.token_dependencies import (
    TokenPrincipal,
    require_token_permission,
)

from backend.campus.config import CampusSettings
from backend.campus.dependencies import get_campus_settings_from_request
from backend.campus.models import InboxEvent, RemoteAvailability
from backend.campus.schemas import AvailabilityChangedEvent, EventReceipt


internal_router = APIRouter(prefix="/internal", tags=["Campus internal"])

# A concurrent insert of the same inbox id or remote row makes the commit
# fail once; the second pass then sees the committed row.
APPLY_ATTEMPTS = 2


def require_peer_service(
    principal: TokenPrincipal = Depends(
        require_token_permission(Permission.INTERNAL_SYNC)
    ),
    settings: CampusSettings = Depends(get_campus_settings_from_request),
) -> TokenPrincipal:
    """Allow only service tokens issued for another campus."""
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
