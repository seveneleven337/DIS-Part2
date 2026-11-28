from datetime import datetime
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


def normalize_isbn(value: str | None) -> str | None:
    """Strip spaces and hyphens and upper-case an ISBN; check its length and characters."""
    if value is None:
        return None

    normalized = value.replace("-", "").replace(" ", "").upper()

    if len(normalized) == 10:
        valid = normalized[:9].isdigit() and (
            normalized[9].isdigit() or normalized[9] == "X"
        )
    elif len(normalized) == 13:
        valid = normalized.isdigit()
    else:
        valid = False

    if not valid:
        raise ValueError("ISBN must contain 10 or 13 valid characters.")

    return normalized


class BookCreate(BaseModel):
    """Body of POST /books."""

    model_config = ConfigDict(extra="forbid")

    isbn: str | None = Field(default=None, max_length=32)
    title: str = Field(min_length=1, max_length=500)
    subtitle: str | None = Field(default=None, max_length=500)
    authors: list[str] = Field(default_factory=list, max_length=50)
    publisher: str | None = Field(default=None, max_length=255)
    publication_year: int | None = Field(default=None, ge=1000, le=2100)
    language: str = Field(default="en", min_length=2, max_length=16)
    description: str | None = Field(default=None, max_length=10000)
    subjects: list[str] = Field(default_factory=list, max_length=50)

    @field_validator("isbn")
    @classmethod
    def validate_isbn(cls, value: str | None) -> str | None:
        return normalize_isbn(value)

    @field_validator("title", "language")
    @classmethod
    def normalize_required_text(cls, value: str) -> str:
        normalized = value.strip()

        if not normalized:
            raise ValueError("This field cannot be empty.")

        return normalized

    @field_validator("subtitle", "publisher", "description")
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None

        normalized = value.strip()
        return normalized or None

    @field_validator("authors", "subjects")
    @classmethod
    def normalize_string_lists(cls, values: list[str]) -> list[str]:
        normalized = [value.strip() for value in values]

        if any(not value for value in normalized):
            raise ValueError("List entries cannot be empty.")

        return normalized


class BookUpdate(BaseModel):
    """Body of PATCH /books/{id}; only the fields sent change."""

    model_config = ConfigDict(extra="forbid")

    isbn: str | None = Field(default=None, max_length=32)
    title: str | None = Field(default=None, min_length=1, max_length=500)
    subtitle: str | None = Field(default=None, max_length=500)
    authors: list[str] | None = Field(default=None, max_length=50)
    publisher: str | None = Field(default=None, max_length=255)
    publication_year: int | None = Field(default=None, ge=1000, le=2100)
    language: str | None = Field(default=None, min_length=2, max_length=16)
    description: str | None = Field(default=None, max_length=10000)
    subjects: list[str] | None = Field(default=None, max_length=50)

    @model_validator(mode="after")
    def require_at_least_one_field(self):
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided.")

        return self

    @field_validator("isbn")
    @classmethod
    def validate_isbn(cls, value: str | None) -> str | None:
        return normalize_isbn(value)

    @field_validator("title", "language")
    @classmethod
    def normalize_required_text(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("This field cannot be null.")

        normalized = value.strip()

        if not normalized:
            raise ValueError("This field cannot be empty.")

        return normalized

    @field_validator("subtitle", "publisher", "description")
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None

        normalized = value.strip()
        return normalized or None

    @field_validator("authors", "subjects")
    @classmethod
    def normalize_string_lists(
        cls,
        values: list[str] | None,
    ) -> list[str] | None:
        if values is None:
            raise ValueError("This field cannot be null.")

        normalized = [value.strip() for value in values]

        if any(not value for value in normalized):
            raise ValueError("List entries cannot be empty.")

        return normalized


class BookResponse(BaseModel):
    """A book as the API returns it."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    isbn: str | None
    title: str
    subtitle: str | None
    authors: list[str]
    publisher: str | None
    publication_year: int | None
    language: str
    description: str | None
    subjects: list[str]
    created_at: datetime
    updated_at: datetime


class BookListResponse(BaseModel):
    """One page of search results."""

    items: list[BookResponse]
    total: int
    page: int
    page_size: int
    pages: int
