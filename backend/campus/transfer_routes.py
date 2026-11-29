"""HTTP endpoints for 2PC copy transfers.

Public (admin only), on the campus that owns the copy:
    POST /api/campus/transfers          start a transfer, returns its final state
    GET  /api/campus/transfers/{id}     look a transfer up

Internal (service tokens from other campuses only):
    POST /api/campus/internal/transfers/{id}/prepare    destination prepares, answers the vote
    POST /api/campus/internal/transfers/{id}/commit     destination commits its half
    POST /api/campus/internal/transfers/{id}/rollback   destination rolls back its half
    GET  /api/campus/internal/transfers/{id}            owner says what it decided
"""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from library_backend.security.permissions import Permission
from library_backend.security.token_dependencies import (
    TokenPrincipal,
    require_token_permission,
)

from backend.campus.clients import get_peer_client
from backend.campus.internal_routes import require_peer_service
from backend.campus.models import CopyTransfer, TransferState
from backend.campus.schemas import (
    TransferOutcome,
    TransferPrepareRequest,
    TransferRequest,
    TransferResponse,
    TransferStatus,
    TransferVote,
)
from backend.campus.services import LoanWorkflowError
from backend.campus.transfers import (
    TransferContext,
    commit_incoming,
    prepare_incoming,
    rollback_incoming,
    start_transfer,
)
from backend.campus.two_phase import get_two_phase


transfer_router = APIRouter(tags=["Campus transfers"])
internal_transfer_router = APIRouter(
    prefix="/internal/transfers",
    tags=["Campus internal"],
)


def get_transfer_context(
    request: Request,
    two_phase=Depends(get_two_phase),
    peers=Depends(get_peer_client),
) -> TransferContext:
    """Build the transfer context from app state; tests override the parts."""
    state = request.app.state

    if state.session_factory is None:
        raise RuntimeError("Database connection is not configured.")

    return TransferContext(
        settings=state.settings,
        engine=state.engine,
        # Transfers run as "system": they must see every loan on the copy.
        session_factory=state.system_session_factory,
        two_phase=two_phase,
        peers=peers,
    )


def _http_error(exc: LoanWorkflowError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=exc.detail)


@transfer_router.post("/transfers", response_model=TransferResponse)
def create_transfer(
    payload: TransferRequest,
    response: Response,
    principal: TokenPrincipal = Depends(
        require_token_permission(Permission.INVENTORY_TRANSFER)
    ),
    ctx: TransferContext = Depends(get_transfer_context),
) -> CopyTransfer:
    """Move a copy owned by this campus to another campus for good.

    Input: the copy's barcode and the destination campus.
    Output: the transfer. 201 when DONE; 202 when it is committed here and
    the destination still has to be told; 409 when it was rolled back.
    """
    try:
        transfer = start_transfer(
            ctx,
            payload.barcode,
            payload.destination_campus,
            requested_by=principal.user_id,
        )
    except LoanWorkflowError as exc:
        raise _http_error(exc) from None

    if transfer.state in (TransferState.ABORTED, TransferState.ABORTING):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": (
                    "The transfer was rolled back on both campuses."
                    if transfer.state == TransferState.ABORTED
                    else "The transfer was rolled back here; the destination "
                    "will be told to roll back too once it is reachable."
                ),
                "transfer_id": str(transfer.id),
                "state": TransferState(transfer.state).value,
                "reason": transfer.last_error,
            },
        )

    response.status_code = (
        status.HTTP_201_CREATED
        if transfer.state == TransferState.DONE
        else status.HTTP_202_ACCEPTED
    )

    return transfer


@transfer_router.get("/transfers/{transfer_id}", response_model=TransferResponse)
def get_transfer(
    transfer_id: UUID,
    _: TokenPrincipal = Depends(
        require_token_permission(Permission.INVENTORY_TRANSFER)
    ),
    ctx: TransferContext = Depends(get_transfer_context),
) -> CopyTransfer:
    """Look up a transfer this campus coordinated."""
    with ctx.session_factory() as session:
        transfer = session.get(CopyTransfer, transfer_id)

    if transfer is None:
        raise HTTPException(status_code=404, detail="Transfer not found.")

    return transfer


@internal_transfer_router.post("/{transfer_id}/prepare", response_model=TransferVote)
def prepare_transfer(
    transfer_id: UUID,
    payload: TransferPrepareRequest,
    principal: TokenPrincipal = Depends(require_peer_service),
    ctx: TransferContext = Depends(get_transfer_context),
) -> dict:
    """Phase 1 at the destination. 200 is a yes vote, 409 a no."""
    try:
        return prepare_incoming(
            ctx,
            transfer_id,
            source_campus=principal.campus,
            source_barcode=payload.source_barcode,
            catalogue_book_id=payload.catalogue_book_id,
            acquired_at=payload.acquired_at,
        )
    except LoanWorkflowError as exc:
        raise _http_error(exc) from None


@internal_transfer_router.post("/{transfer_id}/commit", response_model=TransferOutcome)
def commit_transfer(
    transfer_id: UUID,
    principal: TokenPrincipal = Depends(require_peer_service),
    ctx: TransferContext = Depends(get_transfer_context),
) -> TransferOutcome:
    """Phase 2 at the destination after a commit decision. Idempotent."""
    try:
        result = commit_incoming(ctx, transfer_id, principal.campus)
    except LoanWorkflowError as exc:
        raise _http_error(exc) from None

    return TransferOutcome(transfer_id=transfer_id, result=result)


@internal_transfer_router.post("/{transfer_id}/rollback", response_model=TransferOutcome)
def rollback_transfer(
    transfer_id: UUID,
    principal: TokenPrincipal = Depends(require_peer_service),
    ctx: TransferContext = Depends(get_transfer_context),
) -> TransferOutcome:
    """Phase 2 at the destination after an abort decision. Idempotent."""
    try:
        result = rollback_incoming(ctx, transfer_id, principal.campus)
    except LoanWorkflowError as exc:
        raise _http_error(exc) from None

    return TransferOutcome(transfer_id=transfer_id, result=result)


@internal_transfer_router.get("/{transfer_id}", response_model=TransferStatus)
def transfer_status(
    transfer_id: UUID,
    principal: TokenPrincipal = Depends(require_peer_service),
    ctx: TransferContext = Depends(get_transfer_context),
) -> TransferStatus:
    """Tell a destination what the owner decided (used by its recovery)."""
    with ctx.session_factory() as session:
        transfer = session.get(CopyTransfer, transfer_id)

    if transfer is None or transfer.destination_campus != principal.campus:
        raise HTTPException(status_code=404, detail="Transfer not found.")

    return TransferStatus(transfer_id=transfer_id, state=TransferState(transfer.state).value)
