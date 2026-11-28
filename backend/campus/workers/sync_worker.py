"""Delivers this campus's outbox to the other campuses.

Run as ``python -m backend.campus.workers.sync_worker``. Each pass reads
due rows, sends them with no database transaction open, then records the
outcome in a short transaction. Delivery is at-least-once; receivers drop
duplicates through their inbox.
"""

import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Protocol

from sqlalchemy import or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from library_backend.database import create_database_engine, create_session_factory

from backend.campus.clients import PeerCampusClient, PeerUnavailableError
from backend.campus.config import CampusSettings, get_campus_settings
from backend.campus.models import CampusBase, OutboxEvent
from backend.campus.services import as_utc, utc_now


logger = logging.getLogger("campus.sync_worker")

MAX_ERROR_LENGTH = 1000


class PeerSender(Protocol):
    def send_event(self, campus_id: str, payload: dict) -> None: ...


@dataclass
class RunReport:
    sent: int = 0
    failed: int = 0
    deferred: int = 0
    failed_campuses: set[str] = field(default_factory=set)


def backoff_delay(attempts: int, settings: CampusSettings) -> timedelta:
    """Exponential backoff: base, 2*base, 4*base, ... capped at max."""
    exponent = max(attempts - 1, 0)
    seconds = min(
        settings.retry_base_seconds * (2 ** min(exponent, 30)),
        settings.retry_max_seconds,
    )

    return timedelta(seconds=seconds)


def _due_events(
    session: Session,
    now: datetime,
    batch_size: int,
) -> list[OutboxEvent]:
    return list(
        session.scalars(
            select(OutboxEvent)
            .where(
                OutboxEvent.sent_at.is_(None),
                or_(
                    OutboxEvent.next_attempt_at.is_(None),
                    OutboxEvent.next_attempt_at <= now,
                ),
            )
            .order_by(OutboxEvent.id)
            .limit(batch_size)
        )
    )


def _deliver_outbox(
    session_factory: sessionmaker[Session],
    settings: CampusSettings,
    peers: PeerSender,
    now: datetime,
    report: RunReport,
) -> None:
    with session_factory() as session:
        due = [
            (row.id, row.destination_campus, row.payload)
            for row in _due_events(session, now, settings.worker_batch_size)
        ]

    for row_id, destination, payload in due:
        # Keep a peer's events in order within a pass: once it fails,
        # leave the rest for the next pass.
        if destination in report.failed_campuses:
            report.deferred += 1
            continue

        error_message: str | None = None

        try:
            peers.send_event(destination, payload)
        except PeerUnavailableError as exc:
            error_message = str(exc)[:MAX_ERROR_LENGTH]

        with session_factory() as session:
            row = session.get(OutboxEvent, row_id)

            if row is None or row.sent_at is not None:
                continue

            row.attempts += 1

            if error_message is None:
                row.sent_at = now
                row.last_error = None
                report.sent += 1
            else:
                row.last_error = error_message
                row.next_attempt_at = now + backoff_delay(row.attempts, settings)
                report.failed += 1
                report.failed_campuses.add(destination)
                logger.warning(
                    "Delivery of outbox row %s to campus %s failed: %s",
                    row_id,
                    destination,
                    error_message,
                )

            session.commit()


def run_once(
    session_factory: sessionmaker[Session],
    settings: CampusSettings,
    peers: PeerSender,
    now: datetime | None = None,
) -> RunReport:
    """Make one delivery pass and report what happened."""
    current_time = as_utc(now) if now is not None else utc_now()
    report = RunReport()

    _deliver_outbox(session_factory, settings, peers, current_time, report)

    return report


def main() -> None:  # pragma: no cover - process entry point
    settings = get_campus_settings()
    logging.basicConfig(level=settings.log_level.upper())

    if not settings.database_url_value:
        raise SystemExit("DATABASE_URL must be set for the sync worker.")

    engine = create_database_engine(settings.database_url_value)
    CampusBase.metadata.create_all(bind=engine)
    session_factory = create_session_factory(engine)
    peers = PeerCampusClient(settings)

    logger.info(
        "Sync worker for campus %s started; peers: %s",
        settings.campus_id,
        ", ".join(sorted(settings.peer_urls)) or "none",
    )

    while True:
        try:
            report = run_once(session_factory, settings, peers)
        except SQLAlchemyError:
            logger.exception("Sync pass failed; retrying.")
            report = RunReport()

        if report.sent or report.failed:
            logger.info(
                "Sync pass: sent=%s failed=%s deferred=%s",
                report.sent,
                report.failed,
                report.deferred,
            )

        time.sleep(settings.worker_poll_interval_seconds)


if __name__ == "__main__":  # pragma: no cover
    main()
