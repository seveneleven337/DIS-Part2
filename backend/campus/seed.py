"""Load this campus's mock copies and loans into its own database.

    docker compose exec campus-a-api python -m backend.campus.seed

Also fills ``remote_availability`` with the other campuses' copies, as if
their availability events had already arrived, so search shows all three
campuses right away. Running it again does nothing.
"""

import sys

from sqlalchemy import func, insert, select, text
from sqlalchemy.orm import Session

from library_backend import mock_data
from library_backend.database import create_database_engine
from backend.campus.config import get_campus_settings
from backend.campus.models import CampusBase, Loan, LoanStatus, PhysicalCopy, RemoteAvailability
from backend.campus.rls import SYSTEM, apply_row_level_security


BATCH = 5000


class SeedConflictError(RuntimeError):
    """The database already has data the mock data would collide with."""


def _insert(session: Session, model, rows: list[dict]) -> None:
    for start in range(0, len(rows), BATCH):
        session.execute(insert(model), rows[start:start + BATCH])


def seed_campus(session: Session, campus_id: str) -> dict[str, int]:
    """Insert this campus's part of the mock data.

    Input: a session on this campus's database and the campus id.
    Output: row counts inserted (empty if the campus was already seeded).
    """
    own = mock_data.campus_data(campus_id)

    if session.get(PhysicalCopy, own.copies[0].id) is not None:
        return {}

    if session.scalar(select(func.count()).select_from(PhysicalCopy)):
        # Mock barcodes start at <campus>-000001 and would clash.
        raise SeedConflictError(
            f"Campus {campus_id} already has copies that aren't mock data. "
            "Seed onto fresh volumes (docker compose down -v, then up)."
        )

    if session.get_bind().dialect.name == "postgresql":
        # Loans are behind row-level security; seeding is system work.
        session.execute(text("SELECT set_config('app.db_role', :role, true)"), {"role": SYSTEM})

    _insert(
        session,
        PhysicalCopy,
        [
            {
                "id": copy.id,
                "catalogue_book_id": copy.book_id,
                "barcode": copy.barcode,
                "status": copy.status,
                "shelf_location": copy.shelf_location,
                "acquired_at": copy.acquired_at,
                "availability_version": 1,
            }
            for copy in own.copies
        ],
    )
    _insert(
        session,
        Loan,
        [
            {
                "id": loan.id,
                "user_id": loan.user_id,
                "copy_id": loan.copy_id,
                "loaned_at": loan.loaned_at,
                "due_at": loan.due_at,
                "returned_at": loan.returned_at,
                "returned_at_campus": loan.returned_at_campus,
                "status": LoanStatus.RETURNED if loan.returned_at else LoanStatus.ACTIVE,
            }
            for loan in own.loans
        ],
    )

    remote = [
        {
            "campus_id": copy.campus_id,
            "copy_id": copy.id,
            "catalogue_book_id": copy.book_id,
            "barcode": copy.barcode,
            "status": copy.status,
            "version": 1,
        }
        for other in mock_data.CAMPUSES
        if other != campus_id
        for copy in mock_data.campus_data(other).copies
    ]
    _insert(session, RemoteAvailability, remote)
    session.commit()

    return {"copies": len(own.copies), "loans": len(own.loans), "remote copies": len(remote)}


def main() -> int:
    settings = get_campus_settings()
    engine = create_database_engine(settings.database_url_value)
    CampusBase.metadata.create_all(bind=engine)
    apply_row_level_security(engine)

    try:
        with Session(engine) as session:
            counts = seed_campus(session, settings.campus_id)
    except SeedConflictError as error:
        print(error, file=sys.stderr)
        return 1
    finally:
        engine.dispose()

    if counts:
        summary = ", ".join(f"{value} {name}" for name, value in counts.items())
        print(f"Campus {settings.campus_id}: inserted {summary}.")
    else:
        print(f"Campus {settings.campus_id}: already seeded, nothing to do.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
