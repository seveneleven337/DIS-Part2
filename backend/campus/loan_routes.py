from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from library_backend.database import get_db_session
from library_backend.security.permissions import Permission
from library_backend.security.token_dependencies import TokenPrincipal

from backend.campus.barcodes import owning_campus_of
from backend.campus.clients import (
    UserNotFoundError,
    UsersApiRejectedError,
    UsersApiUnavailableError,
    UsersClient,
    get_users_client,
)
from backend.campus.config import CampusSettings
from backend.campus.dependencies import (
    get_bearer_token,
    get_campus_settings_from_request,
    require_campus_staff,
)
from backend.campus.models import CopyStatus, Loan, LoanStatus
from backend.campus.schemas import BorrowRequest, LoanResponse, ReturnRequest
from backend.campus.services import (
    LoanWorkflowError,
    close_open_loan,
    lock_copy_by_barcode,
    utc_now,
)


loan_router = APIRouter()


def _workflow_http_error(exc: LoanWorkflowError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=exc.detail)


def _copy_already_loaned() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="Copy is already on loan.",
    )


@loan_router.post(
    "/loans",
    response_model=LoanResponse,
    status_code=status.HTTP_201_CREATED,
)
def borrow_copy(
    payload: BorrowRequest,
    _: TokenPrincipal = Depends(require_campus_staff(Permission.LOANS_MANAGE)),
    bearer_token: str = Depends(get_bearer_token),
    users_client: UsersClient = Depends(get_users_client),
    settings: CampusSettings = Depends(get_campus_settings_from_request),
    session: Session = Depends(get_db_session),
) -> LoanResponse:
    """Lend a copy owned by this campus to a user."""
    owner = owning_campus_of(payload.barcode)

    if owner is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Copy not found.",
        )

    if owner != settings.campus_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Copy belongs to campus {owner}; borrow it there.",
        )

    # 1. Eligibility, before any database work, so no transaction or row
    #    lock is held during the network call.
    try:
        active = users_client.is_active(payload.user_id, bearer_token)
    except UsersApiUnavailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Users service is unavailable; cannot verify the borrower.",
        ) from None
    except UserNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        ) from None
    except UsersApiRejectedError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Users service rejected the librarian's credentials.",
        ) from None

    if not active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User is not allowed to borrow.",
        )

    # 2. Borrow transaction: lock the copy row, check, insert, update.
    try:
        physical_copy = lock_copy_by_barcode(session, payload.barcode)
    except LoanWorkflowError as exc:
        session.rollback()
        raise _workflow_http_error(exc) from None

    if physical_copy.status == CopyStatus.LOANED:
        session.rollback()
        raise _copy_already_loaned()

    if physical_copy.status != CopyStatus.AVAILABLE:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Copy is not available ({physical_copy.status.value}).",
        )

    now = utc_now()
    loan = Loan(
        user_id=payload.user_id,
        copy_id=physical_copy.id,
        loaned_at=now,
        due_at=now + timedelta(days=settings.loan_period_days),
        status=LoanStatus.ACTIVE,
    )
    loan.copy = physical_copy
    physical_copy.status = CopyStatus.LOANED
    session.add(loan)

    try:
        session.commit()
    except IntegrityError:
        # The partial unique index caught a concurrent open loan.
        session.rollback()
        raise _copy_already_loaned() from None

    return LoanResponse.from_loan(loan)


@loan_router.post("/returns", response_model=LoanResponse)
def return_copy(
    payload: ReturnRequest,
    _: TokenPrincipal = Depends(require_campus_staff(Permission.LOANS_MANAGE)),
    settings: CampusSettings = Depends(get_campus_settings_from_request),
    session: Session = Depends(get_db_session),
) -> LoanResponse:
    """Take back a copy handed in at this campus."""
    owner = owning_campus_of(payload.barcode)

    if owner is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Copy not found.",
        )

    if owner != settings.campus_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Copy belongs to campus {owner}.",
        )

    try:
        physical_copy = lock_copy_by_barcode(session, payload.barcode)
        loan = close_open_loan(
            session,
            physical_copy,
            returned_at=utc_now(),
            returned_at_campus=settings.campus_id,
            copy_status_after=CopyStatus.AVAILABLE,
        )
    except LoanWorkflowError as exc:
        session.rollback()
        raise _workflow_http_error(exc) from None

    session.commit()

    return LoanResponse.from_loan(loan)
