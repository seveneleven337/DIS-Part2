from math import ceil
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import String, cast, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from library_backend.database import get_db_session
from library_backend.security.permissions import Permission
from library_backend.security.token_dependencies import (
    TokenPrincipal,
    require_token_permission,
)

from backend.catalogue.models import Book
from backend.catalogue.read_replicas import get_read_session
from backend.catalogue.schemas import (
    BookCreate,
    BookListResponse,
    BookResponse,
    BookUpdate,
)


router = APIRouter(prefix="/api/catalogue", tags=["Catalogue"])


@router.get("/health")
def catalogue_health() -> dict[str, str]:
    """Expose the catalogue API health endpoint."""
    return {
        "status": "healthy",
        "service": "catalogue-api",
    }


@router.get("/books", response_model=BookListResponse)
def list_books(
    q: str | None = Query(default=None, min_length=1, max_length=200),
    title: str | None = Query(default=None, min_length=1, max_length=500),
    author: str | None = Query(default=None, min_length=1, max_length=255),
    isbn: str | None = Query(default=None, min_length=1, max_length=32),
    publisher: str | None = Query(default=None, min_length=1, max_length=255),
    language: str | None = Query(default=None, min_length=2, max_length=16),
    subject: str | None = Query(default=None, min_length=1, max_length=255),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _: TokenPrincipal = Depends(
        require_token_permission(Permission.CATALOGUE_READ)
    ),
    session: Session = Depends(get_read_session),
) -> BookListResponse:
    """Search and list global bibliographic records."""
    statement = select(Book)

    if q:
        pattern = f"%{q.strip().lower()}%"
        statement = statement.where(
            or_(
                func.lower(Book.title).like(pattern),
                func.lower(func.coalesce(Book.subtitle, "")).like(pattern),
                func.lower(cast(Book.authors, String)).like(pattern),
                func.lower(func.coalesce(Book.publisher, "")).like(pattern),
                func.lower(func.coalesce(Book.isbn, "")).like(pattern),
                func.lower(func.coalesce(Book.description, "")).like(pattern),
                func.lower(cast(Book.subjects, String)).like(pattern),
            )
        )

    if title:
        statement = statement.where(
            func.lower(Book.title).like(f"%{title.strip().lower()}%")
        )

    if author:
        statement = statement.where(
            func.lower(cast(Book.authors, String)).like(
                f"%{author.strip().lower()}%"
            )
        )

    if isbn:
        normalized_isbn = isbn.replace("-", "").replace(" ", "").upper()
        statement = statement.where(Book.isbn == normalized_isbn)

    if publisher:
        statement = statement.where(
            func.lower(Book.publisher).like(
                f"%{publisher.strip().lower()}%"
            )
        )

    if language:
        statement = statement.where(
            func.lower(Book.language) == language.strip().lower()
        )

    if subject:
        statement = statement.where(
            func.lower(cast(Book.subjects, String)).like(
                f"%{subject.strip().lower()}%"
            )
        )

    total = session.scalar(
        select(func.count()).select_from(statement.order_by(None).subquery())
    ) or 0

    books = session.scalars(
        statement.order_by(Book.title.asc(), Book.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return BookListResponse(
        items=[BookResponse.model_validate(book) for book in books],
        total=total,
        page=page,
        page_size=page_size,
        pages=ceil(total / page_size) if total else 0,
    )


@router.get("/books/{book_id}", response_model=BookResponse)
def get_book(
    book_id: UUID,
    _: TokenPrincipal = Depends(
        require_token_permission(Permission.CATALOGUE_READ)
    ),
    session: Session = Depends(get_read_session),
) -> Book:
    """Retrieve a bibliographic record by its UUID."""
    book = session.get(Book, book_id)

    if book is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Book not found.",
        )

    return book


@router.post(
    "/books",
    response_model=BookResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_book(
    payload: BookCreate,
    _: TokenPrincipal = Depends(
        require_token_permission(Permission.CATALOGUE_MANAGE)
    ),
    session: Session = Depends(get_db_session),
) -> Book:
    """Create a global bibliographic record."""
    book = Book(**payload.model_dump())

    session.add(book)

    try:
        session.commit()
        session.refresh(book)
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A book with this ISBN already exists.",
        ) from None

    return book


@router.patch("/books/{book_id}", response_model=BookResponse)
def update_book(
    book_id: UUID,
    payload: BookUpdate,
    _: TokenPrincipal = Depends(
        require_token_permission(Permission.CATALOGUE_MANAGE)
    ),
    session: Session = Depends(get_db_session),
) -> Book:
    """Update an existing bibliographic record."""
    book = session.get(Book, book_id)

    if book is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Book not found.",
        )

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(book, field, value)

    try:
        session.commit()
        session.refresh(book)
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A book with this ISBN already exists.",
        ) from None

    return book


@router.delete(
    "/books/{book_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_book(
    book_id: UUID,
    _: TokenPrincipal = Depends(
        require_token_permission(Permission.CATALOGUE_MANAGE)
    ),
    session: Session = Depends(get_db_session),
) -> None:
    """Delete a global bibliographic record."""
    book = session.get(Book, book_id)

    if book is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Book not found.",
        )

    session.delete(book)
    session.commit()
