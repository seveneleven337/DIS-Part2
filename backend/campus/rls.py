"""Row-level security on loans (Part 1, 4.2).

The API already filters loans by user, but the database enforces it as
well, so a bug in a query can't show a student someone else's loans.

How it works:
- Every campus session carries a database role in ``session.info``:
  "student" (plus the user id), "staff" (librarians and admins) or
  "system" (other campuses' services, the sync worker, transfers).
- At the start of each transaction the role and user id are put into
  ``app.db_role`` and ``app.user_id`` with ``set_config(..., true)``,
  which only lasts for that transaction.
- The ``loans`` policy lets staff and system see everything, lets a
  student see only rows with their own ``user_id``, and shows nothing
  when no role was set. Only staff and system may write loans.
- ``FORCE ROW LEVEL SECURITY`` makes the policy apply to the campus API
  role too, even though it owns the table.
- The same hook sets ``lock_timeout`` for the transaction.

SQLite (the unit tests) has no RLS, so the hook does nothing there.
"""

from fastapi import Request
from sqlalchemy import Engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from library_backend.security.permissions import Role
from jwt import InvalidTokenError

from library_backend.security.tokens import TokenConfigurationError, decode_access_token


DB_ROLE = "db_role"
DB_USER_ID = "db_user_id"

STUDENT = "student"
STAFF = "staff"
SYSTEM = "system"

_ROLE_MAP = {
    Role.ADMIN.value: STAFF,
    Role.LIBRARIAN.value: STAFF,
    Role.SERVICE.value: SYSTEM,
    Role.STUDENT.value: STUDENT,
}

POLICY_NAME = "loans_visible_to_caller"

_POLICY_SQL = f"""
CREATE POLICY {POLICY_NAME} ON loans
    USING (
        current_setting('app.db_role', true) IN ('{STAFF}', '{SYSTEM}')
        OR (
            current_setting('app.db_role', true) = '{STUDENT}'
            AND user_id = nullif(current_setting('app.user_id', true), '')::uuid
        )
    )
    WITH CHECK (current_setting('app.db_role', true) IN ('{STAFF}', '{SYSTEM}'))
"""


def db_role_for(token_role: str | None) -> str | None:
    """Map a token role to the database role. Unknown roles get none (see nothing)."""
    return _ROLE_MAP.get(token_role or "")


def apply_row_level_security(engine: Engine) -> None:
    """Enable RLS and create the loans policy if missing. Safe to run at every start."""
    if engine.dialect.name != "postgresql":
        return

    with engine.begin() as connection:
        connection.execute(text("ALTER TABLE loans ENABLE ROW LEVEL SECURITY"))
        connection.execute(text("ALTER TABLE loans FORCE ROW LEVEL SECURITY"))

        exists = connection.scalar(
            text(
                "SELECT 1 FROM pg_policies "
                "WHERE tablename = 'loans' AND policyname = :name"
            ),
            {"name": POLICY_NAME},
        )

        if not exists:
            connection.execute(text(_POLICY_SQL))


# Every campus transaction gives up on a row lock after this long instead
# of waiting forever (e.g. behind a transfer that is stuck prepared).
# Part 1, 7.3. Transfers lower it further for themselves.
LOCK_TIMEOUT = "3s"


def _set_transaction_role(session: Session, _transaction, connection) -> None:
    if connection.dialect.name != "postgresql":
        return

    role = session.info.get(DB_ROLE)

    # Without a role nothing is set, and the policy shows no loans.
    connection.execute(
        text(
            "SELECT set_config('lock_timeout', :lock_timeout, true), "
            "set_config('app.db_role', :role, true), "
            "set_config('app.user_id', :user_id, true)"
        ),
        {
            "lock_timeout": LOCK_TIMEOUT,
            "role": role or "",
            "user_id": str(session.info.get(DB_USER_ID) or "") if role else "",
        },
    )


def install_rls_hook(session_factory: sessionmaker[Session]) -> None:
    """Make every transaction from this factory carry its session's role."""
    event.listen(session_factory, "after_begin", _set_transaction_role)


def make_system_session_factory(session_factory: sessionmaker[Session]) -> sessionmaker[Session]:
    """A factory for work no person is behind (worker, transfers)."""
    system_factory = sessionmaker(**{**session_factory.kw, "info": {DB_ROLE: SYSTEM}})
    install_rls_hook(system_factory)

    return system_factory


def get_campus_db_session(request: Request):
    """Replaces ``get_db_session`` in campus apps: same session, plus the caller's role.

    The token is decoded again here (it's cheap and local). Endpoints still
    check it properly through their own auth dependencies; a missing or
    bad token just means no database role, so no loans are visible.
    """
    session_factory = request.app.state.session_factory

    if session_factory is None:
        raise RuntimeError("Database connection is not configured.")

    session = session_factory()
    session.info.update(_caller_role(request))

    try:
        yield session
    finally:
        session.close()


def _caller_role(request: Request) -> dict:
    header = request.headers.get("Authorization", "")
    scheme, _, token = header.partition(" ")

    if scheme.lower() != "bearer" or not token:
        return {}

    try:
        claims = decode_access_token(token, request.app.state.settings)
    except (InvalidTokenError, TokenConfigurationError):
        return {}

    role = db_role_for(claims.get("role"))

    if role is None:
        return {}

    return {DB_ROLE: role, DB_USER_ID: claims.get("sub")}
