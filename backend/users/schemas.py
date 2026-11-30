import re
from datetime import datetime
from uuid import UUID

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from library_backend.campuses import CampusId


class RegisterRequest(BaseModel):
    """Body of POST /api/auth/register (always a student)."""

    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=5, max_length=320)
    password: str = Field(min_length=12, max_length=128)
    campus_id: CampusId | None = None

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        normalized = value.strip().lower()

        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized):
            raise ValueError("A valid email address is required.")

        return normalized


# Roles an admin may give a person. "service" is only for campus services.
PersonRole = Literal["student", "librarian", "admin"]


class AdminUserCreate(RegisterRequest):
    """Body of POST /api/admin/users."""

    role: PersonRole = "student"

    @model_validator(mode="after")
    def librarian_needs_campus(self) -> "AdminUserCreate":
        if self.role == "librarian" and self.campus_id is None:
            raise ValueError("A librarian needs a campus_id.")

        return self


class AdminUserUpdate(BaseModel):
    """Fields an admin can change. Only the fields sent are updated."""

    model_config = ConfigDict(extra="forbid")

    role: PersonRole | None = None
    campus_id: CampusId | None = None
    is_active: bool | None = None


class ProfileUpdate(BaseModel):
    """Body of PATCH /api/auth/me: what a user may change about themselves.

    The current password is always required, so a stolen token alone
    can't take over the account.
    """

    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(min_length=1, max_length=128)
    email: str | None = Field(default=None, min_length=5, max_length=320)
    new_password: str | None = Field(default=None, min_length=12, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str | None) -> str | None:
        if value is None:
            return None

        normalized = value.strip().lower()

        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized):
            raise ValueError("A valid email address is required.")

        return normalized

    @model_validator(mode="after")
    def something_to_change(self) -> "ProfileUpdate":
        if self.email is None and self.new_password is None:
            raise ValueError("Send a new email, a new password, or both.")

        return self


class LoginRequest(BaseModel):
    """Body of POST /api/auth/login."""

    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=5, max_length=320)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        normalized = value.strip().lower()

        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized):
            raise ValueError("A valid email address is required.")

        return normalized


class UserResponse(BaseModel):
    """A user account without its password hash."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    role: str
    campus_id: CampusId | None
    is_active: bool
    created_at: datetime


class UserPage(BaseModel):
    """One page of users."""

    items: list[UserResponse]
    total: int
    page: int
    page_size: int
    pages: int


class TokenResponse(BaseModel):
    """Answer to a login: the access token and the user."""

    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class EligibilityResponse(BaseModel):
    """Whether a user may borrow right now."""

    user_id: UUID
    active: bool


class AuditEntry(BaseModel):
    """One audit log row."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    actor_id: UUID | None
    action: str
    target_user_id: UUID | None
    details: dict
    at: datetime


class AuditPage(BaseModel):
    """One page of audit log rows, newest first."""

    items: list[AuditEntry]
    total: int
    page: int
    page_size: int
    pages: int
