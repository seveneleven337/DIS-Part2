from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, HTTPException
from sqlalchemy import Engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from library_backend.config import Settings, get_settings
from library_backend.database import (
    create_database_engine,
    create_session_factory,
)


DOCUMENTATION_PATHS = {
    "users-api": "users",
    "catalogue-api": "catalogue",
    "campus-a-api": "campus-a",
    "campus-b-api": "campus-b",
    "campus-c-api": "campus-c",
}


def create_app(
    settings: Settings | None = None,
    engine: Engine | None = None,
) -> FastAPI:
    """Create a FastAPI application with optional database injection."""
    application_settings = settings or get_settings()

    owns_engine = engine is None
    database_engine = engine

    if database_engine is None and application_settings.database_url_value:
        database_engine = create_database_engine(
            application_settings.database_url_value
        )

    session_factory: sessionmaker[Session] | None = None

    if database_engine is not None:
        session_factory = create_session_factory(database_engine)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield

        if owns_engine and database_engine is not None:
            database_engine.dispose()

    documentation_suffix = DOCUMENTATION_PATHS.get(
        application_settings.service_name
    )

    if documentation_suffix:
        docs_url = f"/docs/{documentation_suffix}"
        redoc_url = f"/redoc/{documentation_suffix}"
        openapi_url = f"/openapi/{documentation_suffix}.json"
    else:
        docs_url = "/docs"
        redoc_url = "/redoc"
        openapi_url = "/openapi.json"

    app = FastAPI(
        title=application_settings.service_name,
        version="0.1.0",
        lifespan=lifespan,
        docs_url=docs_url,
        redoc_url=redoc_url,
        openapi_url=openapi_url,
    )

    app.state.settings = application_settings
    app.state.engine = database_engine
    app.state.session_factory = session_factory

    @app.get("/health/live", tags=["Health"])
    def health_live() -> dict[str, str]:
        """Confirm that the application process is running."""
        return {
            "status": "alive",
            "service": application_settings.service_name,
        }

    @app.get("/health/ready", tags=["Health"])
    def health_ready() -> dict[str, str]:
        """Confirm that the application can access its database."""
        if session_factory is None:
            raise HTTPException(
                status_code=503,
                detail="Database connection is not configured.",
            )

        try:
            with session_factory() as session:
                session.execute(text("SELECT 1"))

        except SQLAlchemyError:
            raise HTTPException(
                status_code=503,
                detail="Database is unavailable.",
            ) from None

        return {
            "status": "ready",
            "database": "available",
        }

    return app
