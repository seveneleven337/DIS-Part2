from math import ceil
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from library_backend.database import get_db_session
from library_backend.security.permissions import Permission
from library_backend.security.token_dependencies import (
    TokenPrincipal,
    require_token_permission,
)

from backend.campus.barcodes import next_barcode, owning_campus_of
from backend.campus.config import CampusSettings
from backend.campus.dependencies import (
    get_campus_settings_from_request,
    require_campus_staff,
)
from backend.campus.events import peer_campuses, record_availability_change
from backend.campus.internal_routes import internal_router
from backend.campus.loan_routes import loan_router
from backend.campus.transfer_routes import (
    internal_transfer_router,
    transfer_router,
)
from backend.campus.models import CopyStatus, PhysicalCopy, RemoteAvailability
from backend.campus.services import copy_busy, is_lock_timeout
from backend.campus.schemas import (
    AvailabilityResponse,
    CampusAvailability,
    CopyAvailability,
    CopyCreate,
    CopyListResponse,
    CopyResponse,
    CopyUpdate,
)


router = APIRouter(prefix="/api/campus", tags=["Campus"])
router.include_router(loan_router)
router.include_router(internal_router)
router.include_router(transfer_router)
router.include_router(internal_transfer_router)


@router.get("/info")
def campus_info(request: Request) -> dict[str, str]:
    """Return the identity of this campus API instance."""
    settings: CampusSettings = request.app.state.settings

    return {
        "campus_id": settings.campus_id,
        "service": settings.service_name,
    }


def _get_copy_or_404(session: Session, copy_id: UUID) -> PhysicalCopy:
    physical_copy = session.get(PhysicalCopy, copy_id)

    if physical_copy is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Copy not found.",
        )

    return physical_copy


@router.get("/copies", response_model=CopyListResponse)
def list_copies(
    catalogue_book_id: UUID | None = Query(default=None),
    copy_status: CopyStatus | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _: TokenPrincipal = Depends(
        require_token_permission(Permission.INVENTORY_READ)
    ),
    session: Session = Depends(get_db_session),
) -> CopyListResponse:
    """List the physical copies held by this campus."""
    statement = select(PhysicalCopy)

    if catalogue_book_id is not None:
        statement = statement.where(
            PhysicalCopy.catalogue_book_id == catalogue_book_id
        )

    if copy_status is not None:
        statement = statement.where(PhysicalCopy.status == copy_status)

    total = session.scalar(
        select(func.count()).select_from(statement.order_by(None).subquery())
    ) or 0

    copies = session.scalars(
        statement.order_by(PhysicalCopy.barcode.asc(), PhysicalCopy.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return CopyListResponse(
        items=[CopyResponse.model_validate(item) for item in copies],
        total=total,
        page=page,
        page_size=page_size,
        pages=ceil(total / page_size) if total else 0,
    )


@router.get("/copies/{copy_id}", response_model=CopyResponse)
def get_copy(
    copy_id: UUID,
    _: TokenPrincipal = Depends(
        require_token_permission(Permission.INVENTORY_READ)
    ),
    session: Session = Depends(get_db_session),
) -> PhysicalCopy:
    """Retrieve one physical copy held by this campus."""
    return _get_copy_or_404(session, copy_id)


BARCODE_GENERATION_ATTEMPTS = 5


@router.post(
    "/copies",
    response_model=CopyResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_copy(
    payload: CopyCreate,
    _: TokenPrincipal = Depends(
        require_campus_staff(Permission.INVENTORY_MANAGE)
    ),
    settings: CampusSettings = Depends(get_campus_settings_from_request),
    session: Session = Depends(get_db_session),
) -> PhysicalCopy:
    """Add a physical copy to this campus's inventory."""
    if (
        payload.barcode is not None
        and owning_campus_of(payload.barcode) != settings.campus_id
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Barcode must start with '{settings.campus_id}-'.",
        )

    attempts = 1 if payload.barcode is not None else BARCODE_GENERATION_ATTEMPTS

    for _attempt in range(attempts):
        physical_copy = PhysicalCopy(
            catalogue_book_id=payload.catalogue_book_id,
            barcode=payload.barcode
            or next_barcode(session, settings.campus_id),
            shelf_location=payload.shelf_location,
            acquired_at=payload.acquired_at,
            status=CopyStatus.AVAILABLE,
        )
        session.add(physical_copy)
        record_availability_change(session, physical_copy, settings.campus_id)

        try:
            session.commit()
        except IntegrityError:
            session.rollback()
            continue

        session.refresh(physical_copy)
        return physical_copy

    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="A copy with this barcode already exists.",
    )


@router.patch("/copies/{copy_id}", response_model=CopyResponse)
def update_copy(
    copy_id: UUID,
    payload: CopyUpdate,
    _: TokenPrincipal = Depends(
        require_campus_staff(Permission.INVENTORY_MANAGE)
    ),
    settings: CampusSettings = Depends(get_campus_settings_from_request),
    session: Session = Depends(get_db_session),
) -> PhysicalCopy:
    """Change a copy's status or shelf location."""
    try:
        physical_copy = session.get(PhysicalCopy, copy_id, with_for_update=True)
    except DBAPIError as exc:
        if not is_lock_timeout(exc):
            raise

        session.rollback()
        busy = copy_busy()
        raise HTTPException(status_code=busy.status_code, detail=busy.detail) from None

    if physical_copy is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Copy not found.",
        )

    changes = payload.model_dump(exclude_unset=True)
    status_changed = (
        "status" in changes and changes["status"] != physical_copy.status
    )

    if physical_copy.status == CopyStatus.TRANSFERRED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This copy has moved to another campus.",
        )

    if status_changed and physical_copy.status == CopyStatus.LOANED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A loaned copy must be returned before its status changes.",
        )

    for field, value in changes.items():
        setattr(physical_copy, field, value)

    if status_changed:
        record_availability_change(session, physical_copy, settings.campus_id)

    session.commit()
    session.refresh(physical_copy)

    return physical_copy


@router.get(
    "/availability/{catalogue_book_id}",
    response_model=AvailabilityResponse,
)
def get_availability(
    catalogue_book_id: UUID,
    _: TokenPrincipal = Depends(
        require_token_permission(Permission.INVENTORY_READ)
    ),
    settings: CampusSettings = Depends(get_campus_settings_from_request),
    session: Session = Depends(get_db_session),
) -> AvailabilityResponse:
    """Copies of a book here, plus what this campus knows about the others."""
    local_copies = session.scalars(
        select(PhysicalCopy)
        .where(
            PhysicalCopy.catalogue_book_id == catalogue_book_id,
            # A copy moved to another campus now shows up there instead.
            PhysicalCopy.status != CopyStatus.TRANSFERRED,
        )
        .order_by(PhysicalCopy.barcode)
    ).all()

    remote_copies = session.scalars(
        select(RemoteAvailability)
        .where(
            RemoteAvailability.catalogue_book_id == catalogue_book_id,
            RemoteAvailability.status != CopyStatus.TRANSFERRED.value,
        )
        .order_by(RemoteAvailability.campus_id, RemoteAvailability.barcode)
    ).all()

    campuses = [
        CampusAvailability(
            campus_id=settings.campus_id,
            authoritative=True,
            available=sum(
                1 for item in local_copies if item.status == CopyStatus.AVAILABLE
            ),
            total=len(local_copies),
            copies=[
                CopyAvailability(
                    copy_id=item.id,
                    barcode=item.barcode,
                    status=CopyStatus(item.status).value,
                    shelf_location=item.shelf_location,
                )
                for item in local_copies
            ],
        )
    ]

    for peer in peer_campuses(settings.campus_id):
        rows = [row for row in remote_copies if row.campus_id == peer]
        campuses.append(
            CampusAvailability(
                campus_id=peer,
                authoritative=False,
                available=sum(
                    1 for row in rows if row.status == CopyStatus.AVAILABLE.value
                ),
                total=len(rows),
                copies=[
                    CopyAvailability(
                        copy_id=row.copy_id,
                        barcode=row.barcode,
                        status=row.status,
                    )
                    for row in rows
                ],
                last_updated_at=max(
                    (row.updated_at for row in rows),
                    default=None,
                ),
            )
        )

    return AvailabilityResponse(
        catalogue_book_id=catalogue_book_id,
        campus_id=settings.campus_id,
        campuses=campuses,
    )
