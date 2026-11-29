"""Load the mock users into the Users DB.

    docker compose exec -e SEED_PASSWORD users-api python -m backend.users.seed

Every mock account gets the password in SEED_PASSWORD (at least 12
characters), hashed once with Argon2. Demo accounts: see
library_backend/mock_data.py (admin@unilib.test, librarian.a@unilib.test,
student1@unilib.test, ...). Running it again does nothing.
"""

import os
import sys

from sqlalchemy import insert
from sqlalchemy.orm import Session

from library_backend import mock_data
from library_backend.config import get_settings
from library_backend.database import create_database_engine
from library_backend.security.passwords import hash_password
from library_backend.users.models import AuditLog, Base, User


def seed_users(session: Session, password: str) -> int:
    """Insert all mock users.

    Input: a session on the Users DB and the shared password.
    Output: how many users were inserted (0 if they were already there).
    """
    if session.get(User, mock_data.users()[0].id) is not None:
        return 0

    password_hash = hash_password(password)
    rows = [
        {
            "id": user.id,
            "email": user.email,
            "password_hash": password_hash,
            "role": user.role,
            "campus_id": user.campus_id,
            "is_active": user.is_active,
        }
        for user in mock_data.users()
    ]

    session.execute(insert(User), rows)
    session.add(
        AuditLog(action="MOCK_DATA_LOADED", details={"users": len(rows), "seed": mock_data.SEED})
    )
    session.commit()

    return len(rows)


def main() -> int:
    password = os.environ.get("SEED_PASSWORD", "")

    if len(password) < 12:
        print("Set SEED_PASSWORD (12+ characters) for the mock accounts.", file=sys.stderr)
        return 1

    settings = get_settings()
    engine = create_database_engine(settings.database_url_value)
    Base.metadata.create_all(bind=engine)

    with Session(engine) as session:
        count = seed_users(session, password)

    engine.dispose()
    print(f"Users: inserted {count}." if count else "Users: already seeded, nothing to do.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
