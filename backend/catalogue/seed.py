"""Load the mock books into the catalogue primary (the replicas follow).

    docker compose exec catalogue-api python -m backend.catalogue.seed

Running it again does nothing.
"""

from sqlalchemy import insert
from sqlalchemy.orm import Session

from library_backend import mock_data
from library_backend.database import create_database_engine
from backend.catalogue.config import get_catalogue_settings
from backend.catalogue.models import Book, CatalogueBase


BATCH = 2000


def seed_books(session: Session) -> int:
    """Insert all mock books.

    Input: a session on the catalogue primary.
    Output: how many books were inserted (0 if they were already there).
    """
    if session.get(Book, mock_data.books()[0].id) is not None:
        return 0

    rows = [
        {
            "id": book.id,
            "isbn": book.isbn,
            "title": book.title,
            "authors": book.authors,
            "publisher": book.publisher,
            "publication_year": book.publication_year,
            "language": book.language,
            "description": book.description,
            "subjects": book.subjects,
        }
        for book in mock_data.books()
    ]

    for start in range(0, len(rows), BATCH):
        session.execute(insert(Book), rows[start:start + BATCH])

    session.commit()

    return len(rows)


def main() -> int:
    settings = get_catalogue_settings()
    engine = create_database_engine(settings.database_url_value)
    CatalogueBase.metadata.create_all(bind=engine)

    with Session(engine) as session:
        count = seed_books(session)

    engine.dispose()
    print(f"Books: inserted {count}." if count else "Books: already seeded, nothing to do.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
