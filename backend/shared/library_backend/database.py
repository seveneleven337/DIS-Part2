from collections.abc import Generator

from fastapi import Request
from sqlalchemy import MetaData, create_engine, inspect
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker


def create_database_engine(database_url: str) -> Engine:
    """Create a SQLAlchemy engine with connection health checks."""
    return create_engine(
        database_url,
        pool_pre_ping=True,
    )


def create_session_factory(
    engine: Engine,
) -> sessionmaker[Session]:
    """Create a reusable SQLAlchemy session factory."""
    return sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )


def get_db_session(request: Request) -> Generator[Session, None, None]:
    """Provide a database session to a FastAPI request."""
    session_factory = request.app.state.session_factory

    if session_factory is None:
        raise RuntimeError("Database connection is not configured.")

    session = session_factory()

    try:
        yield session
    finally:
        session.close()


class StaleSchemaError(RuntimeError):
    """The database was created by an older version of the code."""


def check_schema(engine: Engine, metadata: MetaData) -> None:
    """Fail fast if existing tables are missing columns the models expect.

    Tables are made with ``create_all``, which adds missing tables but never
    changes existing ones (there are no migrations). A database volume left
    over from an older version would otherwise start fine and then fail on
    the first request. Input: the engine and the service's metadata.
    Raises ``StaleSchemaError`` naming what is missing and what to run.
    """
    inspector = inspect(engine)
    existing = set(inspector.get_table_names())
    missing = []

    for table in metadata.sorted_tables:
        if table.name not in existing:
            continue

        columns = {column["name"] for column in inspector.get_columns(table.name)}
        missing += [f"{table.name}.{column.name}" for column in table.columns if column.name not in columns]

    if missing:
        raise StaleSchemaError(
            "The database was created by an older version of this project and is "
            f"missing: {', '.join(missing)}. There are no migrations, so recreate "
            "the volumes: docker compose down -v, then docker compose up -d --build."
        )
