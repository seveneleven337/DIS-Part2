"""PostgreSQL prepared transactions (the database half of 2PC).

Each campus API only ever prepares, commits or rolls back transactions in
its own campus database. The coordinator asks the other campus to do its
half over HTTP, so no service connects to another campus's database.

Postgres rules this module follows:
- ``PREPARE TRANSACTION`` ends the session's transaction; the work is kept
  on disk until ``COMMIT PREPARED`` or ``ROLLBACK PREPARED``, even across
  a restart.
- Those two commands can't run inside a transaction block, so they use an
  autocommit connection.
- Only the role that prepared a transaction (or a superuser) can finish it,
  which is always the campus API's own role here.
"""

import re
from datetime import datetime
from typing import Protocol
from uuid import UUID

from fastapi import Request
from sqlalchemy import Engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session


GID_PREFIX = "xfer-"
# xfer-<transfer id>-src on the owner, xfer-<transfer id>-from<owner> on the
# destination, so a destination can tell whom to ask after a crash.
_GID_PATTERN = re.compile(r"^xfer-([0-9a-f]{32})-(src|from[ABC])$")

# How long a transfer waits for a lock before giving up (Part 1, 7.3:
# timeouts instead of distributed deadlock detection). Kept below the
# HTTP timeout between campuses (3 s), so a destination that can't get a
# lock still answers "no" before the owner stops waiting.
TRANSFER_LOCK_TIMEOUT = "2s"


def source_gid(transfer_id) -> str:
    """Transaction id of the owning (source) campus's half."""
    gid = f"{GID_PREFIX}{transfer_id.hex}-src"
    _check_gid(gid)

    return gid


def destination_gid(transfer_id, source_campus: str) -> str:
    """Transaction id of the destination campus's half."""
    gid = f"{GID_PREFIX}{transfer_id.hex}-from{source_campus}"
    _check_gid(gid)

    return gid


def parse_destination_gid(gid: str) -> tuple[UUID, str] | None:
    """Return (transfer id, source campus) for a destination gid, else None."""
    match = _GID_PATTERN.fullmatch(gid)

    if not match or not match.group(2).startswith("from"):
        return None

    return UUID(hex=match.group(1)), match.group(2)[-1]


def _check_gid(gid: str) -> None:
    # The gid is put into SQL as a literal (these commands take no bind
    # parameters), so only this exact shape is ever allowed.
    if not _GID_PATTERN.fullmatch(gid):
        raise ValueError(f"Invalid transaction id: {gid!r}")


class TwoPhase(Protocol):
    """What the transfer code needs from the database; tests swap in a fake."""

    def start(self, session: Session) -> None:
        """Prepare a session for transfer work (e.g. set a lock timeout)."""

    def prepare(self, session: Session, gid: str) -> None:
        """Flush and prepare the session's transaction under ``gid``.

        Takes ownership of the session: the caller must not use it again.
        """

    def commit(self, engine: Engine, gid: str) -> bool:
        """COMMIT PREPARED. Returns False if no such prepared transaction exists."""

    def rollback(self, engine: Engine, gid: str) -> bool:
        """ROLLBACK PREPARED. Returns False if no such prepared transaction exists."""

    def pending(self, engine: Engine) -> dict[str, datetime]:
        """Transfer transactions still prepared in this database: gid -> prepared at."""


class PostgresTwoPhase:
    """The real implementation, used by the running services."""

    def start(self, session: Session) -> None:
        session.execute(text(f"SET LOCAL lock_timeout = '{TRANSFER_LOCK_TIMEOUT}'"))

    def prepare(self, session: Session, gid: str) -> None:
        _check_gid(gid)

        try:
            session.flush()
            session.execute(text(f"PREPARE TRANSACTION '{gid}'"))
            # The server is no longer in a transaction; this commit is a no-op
            # for psycopg and just resets the session's own bookkeeping.
            session.commit()
        finally:
            session.close()

    def _finish(self, engine: Engine, command: str, gid: str) -> bool:
        _check_gid(gid)

        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
            exists = connection.scalar(
                text(
                    "SELECT 1 FROM pg_prepared_xacts "
                    "WHERE gid = :gid AND database = current_database()"
                ),
                {"gid": gid},
            )

            if not exists:
                return False

            try:
                connection.execute(text(f"{command} '{gid}'"))
            except DBAPIError:
                # Another process (the API or the worker) finished it first.
                return False

        return True

    def commit(self, engine: Engine, gid: str) -> bool:
        return self._finish(engine, "COMMIT PREPARED", gid)

    def rollback(self, engine: Engine, gid: str) -> bool:
        return self._finish(engine, "ROLLBACK PREPARED", gid)

    def pending(self, engine: Engine) -> dict[str, datetime]:
        with engine.connect() as connection:
            rows = connection.execute(
                text(
                    "SELECT gid, prepared FROM pg_prepared_xacts "
                    "WHERE database = current_database() AND gid LIKE :prefix"
                ),
                {"prefix": f"{GID_PREFIX}%"},
            ).all()

        return {gid: prepared for gid, prepared in rows}


def get_two_phase(request: Request) -> TwoPhase:
    """FastAPI dependency. ``app.state.two_phase`` lets tests use a fake."""
    return getattr(request.app.state, "two_phase", None) or PostgresTwoPhase()
