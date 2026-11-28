from math import ceil
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from library_backend.database import get_db_session
from library_backend.security.permissions import Permission
from library_backend.security.token_dependencies import (
    TokenPrincipal,
    require_token_permission,
)

from backend.campus.config import CampusSettings
from backend.campus.models import CopyStatus, PhysicalCopy
from backend.campus.schemas import CopyListResponse, CopyResponse


router = APIRouter(prefix="/api/campus", tags=["Campus"])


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
