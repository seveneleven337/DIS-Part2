from datetime import date, datetime
from enum import Enum
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    Enum as SQLAlchemyEnum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    mapped_column,
    relationship,
)


class CampusBase(DeclarativeBase):
    """Base class for campus-owned database models."""


class CopyStatus(str, Enum):
    """Operational status of a physical library copy."""

    AVAILABLE = "AVAILABLE"
    LOANED = "LOANED"
    # Returned at another campus and on its way back to the owner.
    IN_TRANSIT = "IN_TRANSIT"
    RESERVED = "RESERVED"
    MAINTENANCE = "MAINTENANCE"
    LOST = "LOST"
    WITHDRAWN = "WITHDRAWN"
    # Moved permanently to another campus by a 2PC transfer. The row stays
    # so old loans still point at something.
    TRANSFERRED = "TRANSFERRED"


class PhysicalCopy(CampusBase):
    """A physical copy of a bibliographic item owned by one campus."""

    __tablename__ = "physical_copies"

    __table_args__ = (
        UniqueConstraint(
            "barcode",
            name="uq_physical_copies_barcode",
        ),
        CheckConstraint(
            "length(trim(barcode)) > 0",
            name="ck_physical_copies_barcode_not_empty",
        ),
        Index(
            "ix_physical_copies_catalogue_book_status",
            "catalogue_book_id",
            "status",
        ),
        Index(
            "ix_physical_copies_status",
            "status",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )

    catalogue_book_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )

    barcode: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    status: Mapped[CopyStatus] = mapped_column(
        SQLAlchemyEnum(
            CopyStatus,
            name="physical_copy_status",
            native_enum=False,
            create_constraint=True,
            validate_strings=True,
            values_callable=lambda enum: [item.value for item in enum],
        ),
        nullable=False,
        default=CopyStatus.AVAILABLE,
    )

    shelf_location: Mapped[str | None] = mapped_column(
        String(120),
        nullable=True,
    )

    acquired_at: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
    )

    # Bumped on every availability change, under the copy's row lock.
    # Other campuses keep only the highest version they have seen.
    availability_version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class LoanStatus(str, Enum):
    """Lifecycle state of a loan."""

    ACTIVE = "ACTIVE"
    RETURNED = "RETURNED"


class Loan(CampusBase):
    """A loan of one physical copy owned by this campus.

    Only the user's id is stored; personal data stays in the Users service.
    """

    __tablename__ = "loans"

    __table_args__ = (
        # A copy can have at most one open loan.
        Index(
            "uq_loans_copy_open",
            "copy_id",
            unique=True,
            postgresql_where=text("returned_at IS NULL"),
            sqlite_where=text("returned_at IS NULL"),
        ),
        Index("ix_loans_user_id", "user_id"),
        CheckConstraint(
            "(status = 'ACTIVE' AND returned_at IS NULL)"
            " OR (status = 'RETURNED' AND returned_at IS NOT NULL)",
            name="ck_loans_status_matches_returned_at",
        ),
        CheckConstraint(
            "due_at > loaned_at",
            name="ck_loans_due_after_loaned",
        ),
        CheckConstraint(
            "returned_at_campus IS NULL"
            " OR returned_at_campus IN ('A', 'B', 'C')",
            name="ck_loans_returned_at_campus_valid",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )

    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )

    copy_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("physical_copies.id"),
        nullable=False,
    )

    loaned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    due_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    returned_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    returned_at_campus: Mapped[str | None] = mapped_column(
        String(1),
        nullable=True,
    )

    status: Mapped[LoanStatus] = mapped_column(
        SQLAlchemyEnum(
            LoanStatus,
            name="loan_status",
            native_enum=False,
            create_constraint=True,
            validate_strings=True,
            values_callable=lambda enum: [item.value for item in enum],
        ),
        nullable=False,
        default=LoanStatus.ACTIVE,
    )

    copy: Mapped[PhysicalCopy] = relationship(lazy="joined")


# BIGINT identity in Postgres; SQLite only autoincrements INTEGER keys.
_BigIntId = BigInteger().with_variant(Integer, "sqlite")


class OutboxEvent(CampusBase):
    """An event waiting to be delivered to one other campus.

    Written in the same transaction as the change it describes. One row
    per destination so each peer is retried independently.
    """

    __tablename__ = "outbox_events"

    __table_args__ = (
        UniqueConstraint(
            "event_id",
            "destination_campus",
            name="uq_outbox_events_event_destination",
        ),
        Index(
            "ix_outbox_events_pending",
            "next_attempt_at",
            "id",
            postgresql_where=text("sent_at IS NULL"),
            sqlite_where=text("sent_at IS NULL"),
        ),
        CheckConstraint(
            "destination_campus IN ('A', 'B', 'C')",
            name="ck_outbox_events_destination_valid",
        ),
    )

    id: Mapped[int] = mapped_column(
        _BigIntId,
        primary_key=True,
        autoincrement=True,
    )

    event_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )

    event_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    destination_campus: Mapped[str] = mapped_column(
        String(1),
        nullable=False,
    )

    payload: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    attempts: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )

    next_attempt_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    last_error: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )


class InboxEvent(CampusBase):
    """Ids of events already applied, so redeliveries are ignored."""

    __tablename__ = "inbox_events"

    event_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
    )

    event_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    source_campus: Mapped[str] = mapped_column(
        String(1),
        nullable=False,
    )

    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


class RemoteAvailability(CampusBase):
    """What this campus last heard about a copy owned by another campus.

    Eventually consistent and only a hint; the owner is authoritative.
    """

    __tablename__ = "remote_availability"

    __table_args__ = (
        Index(
            "ix_remote_availability_catalogue_book",
            "catalogue_book_id",
        ),
        CheckConstraint(
            "campus_id IN ('A', 'B', 'C')",
            name="ck_remote_availability_campus_valid",
        ),
    )

    campus_id: Mapped[str] = mapped_column(
        String(1),
        primary_key=True,
    )

    copy_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
    )

    catalogue_book_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )

    barcode: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    # Plain text, not an enum: a peer may know statuses this one does not.
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
    )

    version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class PendingReturn(CampusBase):
    """A copy of another campus handed in here, to be reported to its owner.

    Written before the owner is contacted; ``delivered_at`` is set once the
    owner has closed the loan. ``rejected_at`` marks a return the owner
    refused for good (for example, the copy was not on loan).
    """

    __tablename__ = "pending_returns"

    __table_args__ = (
        # At most one outstanding return per copy.
        Index(
            "uq_pending_returns_barcode_outstanding",
            "barcode",
            unique=True,
            postgresql_where=text(
                "delivered_at IS NULL AND rejected_at IS NULL"
            ),
            sqlite_where=text("delivered_at IS NULL AND rejected_at IS NULL"),
        ),
        CheckConstraint(
            "owner_campus IN ('A', 'B', 'C')",
            name="ck_pending_returns_owner_valid",
        ),
    )

    # Sent to the owner as the idempotency key.
    request_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )

    barcode: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    owner_campus: Mapped[str] = mapped_column(
        String(1),
        nullable=False,
    )

    # The real hand-in time at this campus.
    returned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    attempts: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )

    next_attempt_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    delivered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    rejected_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    last_error: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )


class TransferState(str, Enum):
    """Coordinator's view of a copy transfer.

    PREPARING: nothing decided yet; recovery aborts it after a timeout.
    COMMITTING: the decision is commit; retried until both sides commit.
    ABORTING: the decision is abort; retried until both sides roll back.
    DONE / ABORTED: finished on both campuses.
    """

    PREPARING = "PREPARING"
    COMMITTING = "COMMITTING"
    ABORTING = "ABORTING"
    DONE = "DONE"
    ABORTED = "ABORTED"


class CopyTransfer(CampusBase):
    """Decision log of a transfer this campus coordinates (it owns the copy).

    The row is committed on its own, outside the prepared transactions, so
    the decision survives a crash between the two phases.
    """

    __tablename__ = "copy_transfers"

    __table_args__ = (
        CheckConstraint(
            "destination_campus IN ('A', 'B', 'C')",
            name="ck_copy_transfers_destination_valid",
        ),
        Index("ix_copy_transfers_state", "state"),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )

    copy_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("physical_copies.id"),
        nullable=False,
    )

    source_barcode: Mapped[str] = mapped_column(String(64), nullable=False)

    destination_campus: Mapped[str] = mapped_column(String(1), nullable=False)

    # Filled in from the destination's vote.
    destination_barcode: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    state: Mapped[TransferState] = mapped_column(
        SQLAlchemyEnum(
            TransferState,
            name="copy_transfer_state",
            native_enum=False,
            create_constraint=True,
            validate_strings=True,
            values_callable=lambda enum: [item.value for item in enum],
        ),
        nullable=False,
        default=TransferState.PREPARING,
    )

    requested_by: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)

    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class IncomingTransfer(CampusBase):
    """A copy received from another campus, written inside the prepared transaction.

    After COMMIT PREPARED the row exists; after ROLLBACK PREPARED it does
    not. That lets the destination answer "did this transfer happen?"
    without its own decision log.
    """

    __tablename__ = "incoming_transfers"

    __table_args__ = (
        CheckConstraint(
            "source_campus IN ('A', 'B', 'C')",
            name="ck_incoming_transfers_source_valid",
        ),
    )

    transfer_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)

    source_campus: Mapped[str] = mapped_column(String(1), nullable=False)

    source_barcode: Mapped[str] = mapped_column(String(64), nullable=False)

    copy_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("physical_copies.id"),
        nullable=False,
    )

    # Lets the unit of work insert the copy before this row.
    copy: Mapped[PhysicalCopy] = relationship()

    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
