from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from library_backend.campuses import CampusId

from backend.campus.barcodes import BARCODE_PATTERN, normalize_barcode
from backend.campus.models import CopyStatus, Loan, LoanStatus


# Statuses that only the loan and return workflows may set.
WORKFLOW_ONLY_STATUSES = frozenset({CopyStatus.LOANED, CopyStatus.TRANSFERRED})


def _normalize_optional_text(value: str | None) -> str | None:
    if value is None:
        return None

    normalized = value.strip()
    return normalized or None


class CopyResponse(BaseModel):
    """A physical copy as the API returns it."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    catalogue_book_id: UUID
    barcode: str
    status: CopyStatus
    shelf_location: str | None
    acquired_at: date | None
    created_at: datetime
    updated_at: datetime


class CopyListResponse(BaseModel):
    """One page of copies."""

    items: list[CopyResponse]
    total: int
    page: int
    page_size: int
    pages: int


class CopyCreate(BaseModel):
    """Body of POST /copies. The barcode is generated when left out."""

    model_config = ConfigDict(extra="forbid")

    catalogue_book_id: UUID
    barcode: str | None = Field(default=None, max_length=64)
    shelf_location: str | None = Field(default=None, max_length=120)
    acquired_at: date | None = None

    @field_validator("barcode")
    @classmethod
    def validate_barcode(cls, value: str | None) -> str | None:
        if value is None:
            return None

        normalized = normalize_barcode(value)

        if not BARCODE_PATTERN.fullmatch(normalized):
            raise ValueError(
                "Barcode must look like '<campus letter>-<6 to 12 digits>'."
            )

        return normalized

    @field_validator("shelf_location")
    @classmethod
    def normalize_shelf_location(cls, value: str | None) -> str | None:
        return _normalize_optional_text(value)


class CopyUpdate(BaseModel):
    """Body of PATCH /copies/{id}: status and/or shelf location."""

    model_config = ConfigDict(extra="forbid")

    status: CopyStatus | None = None
    shelf_location: str | None = Field(default=None, max_length=120)

    @model_validator(mode="after")
    def require_at_least_one_field(self):
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided.")

        return self

    @field_validator("status")
    @classmethod
    def reject_workflow_statuses(
        cls,
        value: CopyStatus | None,
    ) -> CopyStatus | None:
        if value is None:
            raise ValueError("Status cannot be null.")

        if value in WORKFLOW_ONLY_STATUSES:
            raise ValueError(
                f"Status {value.value} is set by the loan workflow only."
            )

        return value

    @field_validator("shelf_location")
    @classmethod
    def normalize_shelf_location(cls, value: str | None) -> str | None:
        return _normalize_optional_text(value)


class BorrowRequest(BaseModel):
    """Body of POST /loans: which copy, to whom."""

    model_config = ConfigDict(extra="forbid")

    barcode: str = Field(min_length=1, max_length=64)
    user_id: UUID

    @field_validator("barcode")
    @classmethod
    def normalize(cls, value: str) -> str:
        return normalize_barcode(value)


class ReturnRequest(BaseModel):
    """Body of POST /returns: the barcode of the copy handed in."""

    model_config = ConfigDict(extra="forbid")

    barcode: str = Field(min_length=1, max_length=64)

    @field_validator("barcode")
    @classmethod
    def normalize(cls, value: str) -> str:
        return normalize_barcode(value)


class LoanResponse(BaseModel):
    """A loan with the copy's barcode and book id."""

    id: UUID
    user_id: UUID
    copy_id: UUID
    barcode: str
    catalogue_book_id: UUID
    loaned_at: datetime
    due_at: datetime
    returned_at: datetime | None
    returned_at_campus: str | None
    status: LoanStatus

    @classmethod
    def from_loan(cls, loan: Loan) -> "LoanResponse":
        """Build the response from a Loan with its copy loaded."""
        return cls(
            id=loan.id,
            user_id=loan.user_id,
            copy_id=loan.copy_id,
            barcode=loan.copy.barcode,
            catalogue_book_id=loan.copy.catalogue_book_id,
            loaned_at=loan.loaned_at,
            due_at=loan.due_at,
            returned_at=loan.returned_at,
            returned_at_campus=loan.returned_at_campus,
            status=loan.status,
        )


class LoanListResponse(BaseModel):
    """One page of loans."""

    items: list[LoanResponse]
    total: int
    page: int
    page_size: int
    pages: int


class AvailabilityChangedEvent(BaseModel):
    """Body of POST /internal/events; mirrors the outbox payload."""

    model_config = ConfigDict(extra="forbid")

    event_id: UUID
    event_type: Literal["AVAILABILITY_CHANGED"]
    source_campus: CampusId
    copy_id: UUID
    catalogue_book_id: UUID
    barcode: str = Field(min_length=1, max_length=64)
    status: str = Field(min_length=1, max_length=32)
    version: int = Field(ge=1)
    occurred_at: datetime


class EventReceipt(BaseModel):
    """Answer to POST /internal/events: applied, duplicate or stale."""

    event_id: UUID
    result: Literal["applied", "stale", "duplicate"]


class RemoteReturnResponse(BaseModel):
    """Answer for a copy returned here that another campus owns."""

    request_id: UUID
    barcode: str
    owner_campus: CampusId
    returned_at: datetime
    # FORWARDED: the owner has closed the loan.
    # PENDING: the owner was unreachable; the worker will retry.
    status: Literal["FORWARDED", "PENDING"]


class ForwardedReturn(BaseModel):
    """Body of POST /internal/returns, sent by the receiving campus."""

    model_config = ConfigDict(extra="forbid")

    request_id: UUID
    barcode: str = Field(min_length=1, max_length=64)
    returned_at: datetime
    returned_at_campus: CampusId

    @field_validator("barcode")
    @classmethod
    def normalize(cls, value: str) -> str:
        return normalize_barcode(value)


class ForwardedReturnReceipt(BaseModel):
    """Answer to POST /internal/returns: applied or duplicate."""

    request_id: UUID
    result: Literal["applied", "duplicate"]


class CopyAvailability(BaseModel):
    """One copy in an availability answer."""

    copy_id: UUID
    barcode: str
    status: str
    shelf_location: str | None = None


class CampusAvailability(BaseModel):
    """Availability of a book at one campus."""

    campus_id: CampusId
    # True only for this campus's own copies; other campuses' entries are
    # an eventually consistent hint from their events.
    authoritative: bool
    available: int
    total: int
    copies: list[CopyAvailability]
    last_updated_at: datetime | None = None


class AvailabilityResponse(BaseModel):
    """Availability of a book at all three campuses."""

    catalogue_book_id: UUID
    campus_id: CampusId
    campuses: list[CampusAvailability]


# --- 2PC copy transfers ------------------------------------------------------


class TransferRequest(BaseModel):
    """Body of POST /transfers: move a copy owned here to another campus."""

    model_config = ConfigDict(extra="forbid")

    barcode: str = Field(min_length=1, max_length=64)
    destination_campus: CampusId

    @field_validator("barcode")
    @classmethod
    def normalize(cls, value: str) -> str:
        return normalize_barcode(value)


class TransferResponse(BaseModel):
    """A copy transfer and its 2PC state."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    copy_id: UUID
    source_barcode: str
    destination_campus: CampusId
    destination_barcode: str | None
    state: str
    last_error: str | None
    created_at: datetime
    updated_at: datetime


class TransferPrepareRequest(BaseModel):
    """Body of POST /internal/transfers/{id}/prepare, sent by the owner."""

    model_config = ConfigDict(extra="forbid")

    source_barcode: str = Field(min_length=1, max_length=64)
    catalogue_book_id: UUID
    acquired_at: date | None = None


class TransferVote(BaseModel):
    """Destination's yes vote: the barcode and id the copy gets there."""

    transfer_id: UUID
    barcode: str
    copy_id: UUID


class TransferOutcome(BaseModel):
    """Destination's answer to commit or rollback."""

    transfer_id: UUID
    result: str


class TransferStatus(BaseModel):
    """Owner's decision about a transfer, for a destination's recovery."""

    transfer_id: UUID
    state: str


class CampusStats(BaseModel):
    """Counts for the admin view (Part 1, Figure 4)."""

    campus_id: CampusId
    copies_total: int
    copies_by_status: dict[str, int]
    loans_total: int
    loans_open: int
    loans_overdue: int
    returns_waiting_for_owner: int
    events_not_yet_sent: int
    transfers_open: int
