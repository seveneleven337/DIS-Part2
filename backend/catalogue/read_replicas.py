"""Send catalogue reads to the streaming replicas.

Writes always use the primary. Reads go round-robin over the replicas,
skipping one that can't be reached, and fall back to the primary when
none answer. Replicas are asynchronous, so a read can briefly miss a
book that was just created or changed.
"""

import logging
import threading
from collections.abc import Generator
from dataclasses import dataclass

from fastapi import Request, Response
from sqlalchemy import Engine
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from library_backend.database import create_session_factory


logger = logging.getLogger(__name__)

SOURCE_HEADER = "X-Catalogue-Source"
PRIMARY = "primary"


@dataclass(frozen=True)
class ReadReplica:
    """A replica's name (its host) and session factory."""

    name: str
    session_factory: sessionmaker[Session]


def replica_name(engine: Engine) -> str:
    """Host name of an engine's database, used in X-Catalogue-Source."""
    return make_url(engine.url).host or str(engine.url)


class ReadRouter:
    """Hands out read sessions round-robin over the replicas."""

    def __init__(self, replicas: list[ReadReplica]) -> None:
        self._replicas = replicas
        self._next = 0
        self._lock = threading.Lock()

    @classmethod
    def from_engines(cls, engines: list[Engine]) -> "ReadRouter":
        """Build a router from replica engines."""
        return cls(
            [
                ReadReplica(replica_name(engine), create_session_factory(engine))
                for engine in engines
            ]
        )

    def _rotation(self) -> list[ReadReplica]:
        if not self._replicas:
            return []

        with self._lock:
            start = self._next
            self._next = (self._next + 1) % len(self._replicas)

        return self._replicas[start:] + self._replicas[:start]

    def open_session(self) -> tuple[Session | None, str]:
        """Return a session on the first reachable replica, or (None, primary)."""
        for replica in self._rotation():
            session = replica.session_factory()

            try:
                session.connection()
            except OperationalError:
                session.close()
                logger.warning("Catalogue replica %s is unreachable.", replica.name)
                continue

            return session, replica.name

        return None, PRIMARY


def get_read_session(
    request: Request,
    response: Response,
) -> Generator[Session, None, None]:
    """Provide a read-only session, preferring a replica over the primary."""
    router: ReadRouter | None = getattr(request.app.state, "read_router", None)
    session, source = router.open_session() if router else (None, PRIMARY)

    if session is None:
        primary_factory = request.app.state.session_factory

        if primary_factory is None:
            raise RuntimeError("Database connection is not configured.")

        session = primary_factory()

    response.headers[SOURCE_HEADER] = source

    try:
        yield session
    finally:
        session.close()
