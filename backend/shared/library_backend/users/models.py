from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Index,
    Integer,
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


class AuditLog(Base):
    """Who changed which account, and how (Part 1, 4.1).

    Written in the same transaction as the change it describes, so a
    change without an audit row can't be committed. Rows are only ever
    inserted; nothing in the API updates or deletes them.
    """

    __tablename__ = "audit_log"

    __table_args__ = (
        Index("ix_audit_log_target_user", "target_user_id"),
        Index("ix_audit_log_at", "at"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    # The admin (or "system" command) who did it. Null for the CLI.
    actor_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    target_user_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    # What changed, e.g. {"is_active": [true, false]}. Never passwords.
    details: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
