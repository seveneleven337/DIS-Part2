"""Load mock users and permanent demo accounts into the Users DB."""

import os
import sys
from uuid import uuid5, NAMESPACE_URL

from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from library_backend import mock_data
from library_backend.config import get_settings
from library_backend.database import create_database_engine
from library_backend.security.passwords import hash_password
from library_backend.users.models import AuditLog, Base, User


DEMO_PASSWORD = "testtesttest"

DEMO_ACCOUNTS = (
    {
        "email": "student@library.com",
        "role": "student",
        "campus_id": "A",
    },
    {
        "email": "librarian.a@library.com",
        "role": "librarian",
        "campus_id": "A",
    },
    {
        "email": "librarian.b@library.com",
        "role": "librarian",
        "campus_id": "B",
    },
    {
        "email": "librarian.c@library.com",
        "role": "librarian",
        "campus_id": "C",
    },
    {
        "email": "admin@library.com",
        "role": "admin",
        "campus_id": None,
    },
)


def seed_users(session: Session, password: str) -> int:
    """Insert missing mock users and permanent demo accounts."""

    mock_users = mock_data.users()

    rows = [
        {
            "id": user.id,
            "email": user.email,
            "password_hash": None,
            "role": user.role,
            "campus_id": user.campus_id,
            "is_active": user.is_active,
        }
        for user in mock_users
    ]

    for account in DEMO_ACCOUNTS:
        rows.append(
            {
                "id": uuid5(
                    NAMESPACE_URL,
                    f"library-demo-user:{account['email']}",
                ),
                "email": account["email"],
                "password_hash": None,
                "role": account["role"],
                "campus_id": account["campus_id"],
                "is_active": True,
            }
        )

    emails = [row["email"] for row in rows]

    existing_emails = set(
        session.scalars(
            select(User.email).where(User.email.in_(emails))
        ).all()
    )

    missing_rows = [
        row for row in rows
        if row["email"] not in existing_emails
    ]

    if not missing_rows:
        return 0

    password_hash = hash_password(password)

    for row in missing_rows:
        row["password_hash"] = password_hash

    session.execute(insert(User), missing_rows)

    session.add(
        AuditLog(
            action="DEMO_DATA_LOADED",
            details={
                "users_inserted": len(missing_rows),
                "mock_users": len(mock_users),
                "permanent_demo_accounts": len(DEMO_ACCOUNTS),
                "seed": mock_data.SEED,
            },
        )
    )

    session.commit()

    return len(missing_rows)


def main() -> int:
    settings = get_settings()
    engine = create_database_engine(settings.database_url_value)

    Base.metadata.create_all(bind=engine)

    try:
        with Session(engine) as session:
            count = seed_users(session, DEMO_PASSWORD)
    finally:
        engine.dispose()

    print(
        f"Users: inserted {count}."
        if count
        else "Users: already seeded, nothing to do."
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
