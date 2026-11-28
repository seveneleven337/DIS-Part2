from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    String,
    Uuid,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base class for shared SQLAlchemy models."""


class User(Base):
    """Central user account."""

    __tablename__ = "users"

    __table_args__ = (
        CheckConstraint(
            "campus_id IS NULL OR campus_id IN ('A', 'B', 'C')",
            name="ck_users_campus_id_valid",
        ),
        CheckConstraint(
            "role <> 'librarian' OR campus_id IS NOT NULL",
            name="ck_users_librarian_has_campus",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    email: Mapped[str] = mapped_column(
        String(320),
        unique=True,
        index=True,
        nullable=False,
    )
    password_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    role: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="student",
    )
    campus_id: Mapped[str | None] = mapped_column(
        String(1),
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
