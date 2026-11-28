from datetime import date, datetime
from enum import Enum
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Enum as SQLAlchemyEnum,
    Index,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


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
