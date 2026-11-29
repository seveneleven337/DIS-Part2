from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    DDL,
    DateTime,
    Index,
    Integer,
    JSON,
    String,
    Text,
    Uuid,
    event,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class CatalogueBase(DeclarativeBase):
    """SQLAlchemy metadata for the global catalogue database."""


# Range partitions of books by id (Part 1, 3.3). Book ids are random UUIDs,
# so four equal slices of the UUID space each get about a quarter of the
# books. Bounds are inclusive FROM, exclusive TO.
BOOK_PARTITIONS = (
    ("books_p1", "MINVALUE", "'40000000-0000-0000-0000-000000000000'"),
    ("books_p2", "'40000000-0000-0000-0000-000000000000'", "'80000000-0000-0000-0000-000000000000'"),
    ("books_p3", "'80000000-0000-0000-0000-000000000000'", "'c0000000-0000-0000-0000-000000000000'"),
    ("books_p4", "'c0000000-0000-0000-0000-000000000000'", "MAXVALUE"),
)


class Book(CatalogueBase):
    """Global bibliographic record, independent of physical campus copies.

    On Postgres the table is partitioned by ``id`` (see ``BOOK_PARTITIONS``).
    A unique index on a partitioned table has to include the partition
    key, so ISBN uniqueness there is kept by the ``book_isbns`` table and a
    trigger instead (below). SQLite, used by the unit tests, isn't
    partitioned and keeps a plain unique index.
    """

    __tablename__ = "books"

    __table_args__ = (
        Index("ix_books_title", "title"),
        Index("ix_books_publisher", "publisher"),
        Index("ix_books_language", "language"),
        Index("ix_books_publication_year", "publication_year"),
        Index("ix_books_isbn", "isbn"),
        Index("uq_books_isbn", "isbn", unique=True).ddl_if(dialect="sqlite"),
        {"postgresql_partition_by": "RANGE (id)"},
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )

    isbn: Mapped[str | None] = mapped_column(
        String(13),
        nullable=True,
    )

    title: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )

    subtitle: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )

    authors: Mapped[list[str]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    publisher: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    publication_year: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    language: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="en",
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    subjects: Mapped[list[str]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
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


# One row per ISBN in use. Its primary key does the uniqueness check the
# partitioned books table can't; the trigger keeps it in step with books
# inside the same transaction, so a duplicate ISBN still fails the insert
# or update with a unique violation (IntegrityError in the API).
_ISBN_GUARD_DDL = (
    """
    CREATE TABLE book_isbns (
        isbn VARCHAR(13) PRIMARY KEY,
        book_id UUID NOT NULL
    )
    """,
    """
    CREATE FUNCTION books_keep_isbn_unique() RETURNS trigger AS $$
    BEGIN
        IF TG_OP IN ('UPDATE', 'DELETE') AND OLD.isbn IS NOT NULL THEN
            DELETE FROM book_isbns WHERE isbn = OLD.isbn AND book_id = OLD.id;
        END IF;

        IF TG_OP IN ('INSERT', 'UPDATE') AND NEW.isbn IS NOT NULL THEN
            INSERT INTO book_isbns (isbn, book_id) VALUES (NEW.isbn, NEW.id);
        END IF;

        RETURN NULL;
    END;
    $$ LANGUAGE plpgsql
    """,
    """
    CREATE TRIGGER books_isbn_unique
        AFTER INSERT OR UPDATE OF isbn OR DELETE ON books
        FOR EACH ROW EXECUTE FUNCTION books_keep_isbn_unique()
    """,
)

_POSTGRES_DDL = [
    f"CREATE TABLE {name} PARTITION OF books FOR VALUES FROM ({low}) TO ({high})"
    for name, low, high in BOOK_PARTITIONS
] + list(_ISBN_GUARD_DDL)

# Runs right after CREATE TABLE books, on Postgres only.
for _statement in _POSTGRES_DDL:
    event.listen(
        Book.__table__,
        "after_create",
        DDL(_statement).execute_if(dialect="postgresql"),
    )
