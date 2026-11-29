"""Create the first admin, or promote an existing account to admin.

Run inside the users-api container:

    docker compose exec users-api python -m backend.users.create_admin admin@example.com

The password is read from ADMIN_PASSWORD if set, otherwise prompted for.
"""

import argparse
import getpass
import os
import sys
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from library_backend.config import get_settings
from library_backend.database import create_database_engine
from library_backend.security.passwords import hash_password
from library_backend.users.models import AuditLog, Base, User
from backend.users.schemas import RegisterRequest


def create_or_promote_admin(session: Session, email: str, password: str | None) -> User:
    """Return the admin user. A new account needs a password; an existing one keeps its own."""
    user = session.scalar(select(User).where(User.email == email))

    if user is None:
        if not password:
            raise ValueError("A password is needed to create a new account.")

        user = User(
            id=uuid4(),
            email=email,
            password_hash=hash_password(password),
            role="admin",
            is_active=True,
        )
        session.add(user)
        action = "ADMIN_CREATED"
    else:
        action = "ADMIN_PROMOTED"
        user.role = "admin"
        user.is_active = True

    # actor_id stays empty: this came from the command line, not an account.
    session.add(AuditLog(action=action, target_user_id=user.id, details={"email": email}))

    session.commit()
    session.refresh(user)

    return user


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("email")
    args = parser.parse_args(argv)

    settings = get_settings()

    if not settings.database_url_value:
        print("DATABASE_URL is not set.", file=sys.stderr)
        return 1

    engine = create_database_engine(settings.database_url_value)
    Base.metadata.create_all(bind=engine)

    with Session(engine) as session:
        exists = session.scalar(select(User.id).where(User.email == args.email.strip().lower()))
        password = None

        if exists is None:
            password = os.environ.get("ADMIN_PASSWORD") or getpass.getpass("Password: ")

        try:
            # Reuse registration rules for the email and password.
            checked = RegisterRequest(email=args.email, password=password or "x" * 12)
            user = create_or_promote_admin(session, checked.email, password)
        except ValueError as error:
            print(error, file=sys.stderr)
            return 1

    engine.dispose()
    print(f"{user.email} is an admin.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
