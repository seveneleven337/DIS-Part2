from sqlalchemy import text
from sqlalchemy.engine import Engine

from library_backend.database import (
    create_database_engine,
    create_session_factory,
)


def test_database_engine_executes_sql(tmp_path):
    database_path = tmp_path / "test.db"
    engine = create_database_engine(f"sqlite:///{database_path}")

    try:
        assert isinstance(engine, Engine)

        with engine.connect() as connection:
            result = connection.execute(text("SELECT 1")).scalar_one()

        assert result == 1
    finally:
        engine.dispose()


def test_session_factory_creates_working_sessions(tmp_path):
    database_path = tmp_path / "sessions.db"
    engine = create_database_engine(f"sqlite:///{database_path}")
    session_factory = create_session_factory(engine)

    try:
        with session_factory() as session:
            result = session.execute(text("SELECT 42")).scalar_one()

        assert result == 42
    finally:
        engine.dispose()
