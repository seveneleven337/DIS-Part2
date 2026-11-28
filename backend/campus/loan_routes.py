from datetime import timedelta
from math import ceil
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import Select, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from library_backend.database import get_db_session
from library_backend.security.permissions import Permission
from library_backend.security.token_dependencies import (
    TokenPrincipal,
    require_token_permission,
)

from backend.campus.barcodes import owning_campus_of
from backend.campus.clients import (
    PeerCampusClient,
    UserNotFoundError,
    UsersApiRejectedError,
    UsersApiUnavailableError,
    UsersClient,
    get_peer_client,
    get_users_client,
)
from backend.campus.config import CampusSettings
from backend.campus.dependencies import (
    get_bearer_token,
    get_campus_settings_from_request,
    require_campus_staff,
)
from backend.campus.events import record_availability_change
from backend.campus.models import (
    CopyStatus,
    CopyTransfer,
    Loan,
    LoanStatus,
    OutboxEvent,
    PendingReturn,
    PhysicalCopy,
    TransferState,
)
from backend.campus.remote_returns import forward_pending_return
from backend.campus.schemas import (
    BorrowRequest,
    CampusStats,
    LoanListResponse,
    LoanResponse,
    RemoteReturnResponse,
    ReturnRequest,
)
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
    record_availability_change(session, physical_copy, settings.campus_id)

    try:
        session.commit()
    except IntegrityError:
        # The partial unique index caught a concurrent open loan.
        session.rollback()
        raise _copy_already_loaned() from None

    return LoanResponse.from_loan(loan)


@loan_router.post(
    "/returns",
    response_model=LoanResponse | RemoteReturnResponse,
    responses={
        202: {
            "model": RemoteReturnResponse,
            "description": "Owner unreachable; the return will be retried.",
        },
    },
)
def return_copy(
    payload: ReturnRequest,
    response: Response,
    _: TokenPrincipal = Depends(require_campus_staff(Permission.LOANS_MANAGE)),
    peers: PeerCampusClient = Depends(get_peer_client),
    settings: CampusSettings = Depends(get_campus_settings_from_request),
    session: Session = Depends(get_db_session),
) -> LoanResponse | RemoteReturnResponse:
    """Take back a copy handed in at this campus, whoever owns it."""
    owner = owning_campus_of(payload.barcode)

    if owner is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Copy not found.",
        )

    if owner != settings.campus_id:
        return _return_to_other_campus(
            payload.barcode,
            owner,
            response,
            peers,
            settings,
            session,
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

    record_availability_change(session, physical_copy, settings.campus_id)
    session.commit()

    return LoanResponse.from_loan(loan)


def _return_to_other_campus(
    barcode: str,
    owner: str,
    response: Response,
    peers: PeerCampusClient,
    settings: CampusSettings,
    session: Session,
) -> RemoteReturnResponse:
    """Record the hand-in here, then report it to the owning campus.

    The pending row is committed before the owner is contacted, so the
    return survives a crash or an unreachable owner, and no transaction is
    open during the call. The worker retries anything not delivered.
    """
    now = utc_now()
    pending = PendingReturn(
        request_id=uuid4(),
        barcode=barcode,
        owner_campus=owner,
        returned_at=now,
    )
    session.add(pending)

    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This copy's return is already waiting to reach its owner.",
        ) from None

    outcome = forward_pending_return(session, pending, peers, settings, now)

    if outcome == "rejected":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Campus {owner} refused the return: {pending.last_error}",
        )

    if outcome == "failed":
        response.status_code = status.HTTP_202_ACCEPTED

    return RemoteReturnResponse(
        request_id=pending.request_id,
        barcode=barcode,
        owner_campus=owner,
        returned_at=now,
        status="FORWARDED" if outcome == "delivered" else "PENDING",
    )


def _paginate_loans(
    session: Session,
    statement: Select,
    page: int,
    page_size: int,
) -> LoanListResponse:
    total = session.scalar(
        select(func.count()).select_from(statement.order_by(None).subquery())
    ) or 0

    loans = session.scalars(
        statement.order_by(Loan.loaned_at.desc(), Loan.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).unique().all()

    return LoanListResponse(
        items=[LoanResponse.from_loan(loan) for loan in loans],
        total=total,
        page=page,
        page_size=page_size,
        pages=ceil(total / page_size) if total else 0,
    )


@loan_router.get("/loans/me", response_model=LoanListResponse)
def list_my_loans(
    loan_status: LoanStatus | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    principal: TokenPrincipal = Depends(
        require_token_permission(Permission.LOANS_READ)
    ),
    session: Session = Depends(get_db_session),
) -> LoanListResponse:
    """List the caller's own loans of copies owned by this campus."""
    statement = select(Loan).where(Loan.user_id == principal.user_id)

    if loan_status is not None:
        statement = statement.where(Loan.status == loan_status)

    return _paginate_loans(session, statement, page, page_size)


@loan_router.get("/loans", response_model=LoanListResponse)
def list_loans(
    user_id: UUID | None = Query(default=None),
    loan_status: LoanStatus | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _: TokenPrincipal = Depends(require_campus_staff(Permission.LOANS_MANAGE)),
    session: Session = Depends(get_db_session),
) -> LoanListResponse:
    """List loans of this campus's copies (staff only)."""
    statement = select(Loan)

    if user_id is not None:
        statement = statement.where(Loan.user_id == user_id)

    if loan_status is not None:
        statement = statement.where(Loan.status == loan_status)

    return _paginate_loans(session, statement, page, page_size)


@loan_router.get("/stats", response_model=CampusStats)
def campus_stats(
    _: TokenPrincipal = Depends(require_campus_staff(Permission.LOANS_MANAGE)),
    settings: CampusSettings = Depends(get_campus_settings_from_request),
    session: Session = Depends(get_db_session),
) -> CampusStats:
    """Copies and loans at this campus, plus what is still waiting to sync.

    Output: counts only, no personal data. Staff of this campus or admins.
    """

    def count(statement) -> int:
        return session.scalar(statement) or 0

    by_status = {
        CopyStatus(status_value).value: number
        for status_value, number in session.execute(
            select(PhysicalCopy.status, func.count()).group_by(PhysicalCopy.status)
        ).all()
    }
    open_loans = select(func.count()).select_from(Loan).where(Loan.returned_at.is_(None))

    return CampusStats(
        campus_id=settings.campus_id,
        copies_total=sum(by_status.values()),
        copies_by_status=by_status,
        loans_total=count(select(func.count()).select_from(Loan)),
        loans_open=count(open_loans),
        loans_overdue=count(open_loans.where(Loan.due_at < utc_now())),
        returns_waiting_for_owner=count(
            select(func.count())
            .select_from(PendingReturn)
            .where(PendingReturn.delivered_at.is_(None), PendingReturn.rejected_at.is_(None))
        ),
        events_not_yet_sent=count(
            select(func.count()).select_from(OutboxEvent).where(OutboxEvent.sent_at.is_(None))
        ),
        transfers_open=count(
            select(func.count())
            .select_from(CopyTransfer)
            .where(
                CopyTransfer.state.in_(
                    (TransferState.PREPARING, TransferState.COMMITTING, TransferState.ABORTING)
                )
            )
        ),
    )
