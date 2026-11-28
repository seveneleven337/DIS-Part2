from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from backend.campus.models import CopyStatus


class CopyResponse(BaseModel):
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
    items: list[CopyResponse]
    total: int
    page: int
    page_size: int
    pages: int
