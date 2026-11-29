"""A stand-in for Postgres prepared transactions, for the SQLite tests.

SQLite has no PREPARE TRANSACTION, so ``prepare`` records the session's
pending inserts and updates, rolls the session back, and ``commit`` writes
them later. Like the real thing, prepared work is invisible until it is
committed and survives in ``prepared`` until it is finished. What it can't
show is the row lock a real prepared transaction holds; that part is
covered by tests/infrastructure/test_campus_transfers.py on Postgres.
"""

from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import Engine, inspect
from sqlalchemy.orm import Session

from backend.campus.services import utc_now


@dataclass
class _Prepared:
    engine: Engine
    inserts: list
    updates: list
    prepared_at: datetime


@dataclass
class FakeTwoPhase:
    prepared: dict[str, _Prepared] = field(default_factory=dict)

    def start(self, session: Session) -> None:
        pass

    def prepare(self, session: Session, gid: str) -> None:
        if gid in self.prepared:
            raise RuntimeError(f"{gid} is already prepared")

        inserts = []

        for obj in session.new:
            mapper = inspect(obj).mapper
            values = {
                column.key: getattr(obj, column.key)
                for column in mapper.column_attrs
                if getattr(obj, column.key) is not None
            }
            inserts.append((type(obj), values))

        updates = []

        for obj in session.dirty:
            state = inspect(obj)
            changed = {
                attr.key: attr.history.added[0]
                for attr in state.attrs
                if attr.history.added and attr.key in state.mapper.column_attrs
            }
            updates.append((type(obj), state.identity, changed))

        self.prepared[gid] = _Prepared(session.get_bind(), inserts, updates, utc_now())
        session.rollback()
        session.close()

    def commit(self, engine: Engine, gid: str) -> bool:
        entry = self.prepared.get(gid)

        if entry is None or entry.engine is not engine:
            return False

        del self.prepared[gid]

        with Session(engine) as session:
            for cls, identity, changed in entry.updates:
                obj = session.get(cls, identity)

                for key, value in changed.items():
                    setattr(obj, key, value)

            for cls, values in entry.inserts:
                session.add(cls(**values))

            session.commit()

        return True

    def rollback(self, engine: Engine, gid: str) -> bool:
        entry = self.prepared.get(gid)

        if entry is None or entry.engine is not engine:
            return False

        del self.prepared[gid]

        return True

    def pending(self, engine: Engine) -> dict[str, datetime]:
        return {
            gid: entry.prepared_at
            for gid, entry in self.prepared.items()
            if entry.engine is engine
        }
