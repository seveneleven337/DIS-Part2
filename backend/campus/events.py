"""Cross-campus events written to the outbox."""

from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from library_backend.campuses import CAMPUS_IDS

from backend.campus.models import CopyStatus, OutboxEvent, PhysicalCopy
from backend.campus.services import utc_now


AVAILABILITY_CHANGED = "AVAILABILITY_CHANGED"


def peer_campuses(campus_id: str) -> list[str]:
    """Every campus except this one."""
    return [peer for peer in CAMPUS_IDS if peer != campus_id]


def record_availability_change(
    session: Session,
    physical_copy: PhysicalCopy,
    campus_id: str,
) -> UUID:
    """Bump the copy's version and queue an event for every peer.

    Call inside the transaction that changes the copy (row already locked
    or newly created) so the change and the event commit together.
    """
    physical_copy.availability_version = (
        physical_copy.availability_version or 0
    ) + 1

    if physical_copy.id is None:
        physical_copy.id = uuid4()

    event_id = uuid4()
    payload = {
        "event_id": str(event_id),
        "event_type": AVAILABILITY_CHANGED,
        "source_campus": campus_id,
        "copy_id": str(physical_copy.id),
        "catalogue_book_id": str(physical_copy.catalogue_book_id),
        "barcode": physical_copy.barcode,
        "status": CopyStatus(physical_copy.status).value,
        "version": physical_copy.availability_version,
        "occurred_at": utc_now().isoformat(),
    }

    for peer in peer_campuses(campus_id):
        session.add(
            OutboxEvent(
                event_id=event_id,
                event_type=AVAILABILITY_CHANGED,
                destination_campus=peer,
                payload=payload,
            )
        )

    return event_id
