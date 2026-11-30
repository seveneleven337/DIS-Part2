from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from sqlalchemy import Engine, create_engine

from library_backend.application import create_app
from library_backend.database import check_schema
from backend.catalogue.config import CatalogueSettings, get_catalogue_settings
from backend.catalogue.models import CatalogueBase
from backend.catalogue.read_replicas import ReadRouter
from backend.catalogue.routes import router


REPLICA_CONNECT_TIMEOUT_SECONDS = 2


def create_replica_engine(database_url: str) -> Engine:
    """Engine for a read replica, with a short connect timeout so a down replica is skipped fast."""
    return create_engine(
        database_url,
        pool_pre_ping=True,
        connect_args={"connect_timeout": REPLICA_CONNECT_TIMEOUT_SECONDS},
    )


def create_catalogue_app(
    settings=None,
    engine=None,
    read_engines: list[Engine] | None = None,
) -> FastAPI:
    """Create the global catalogue API application."""
    settings = settings or get_catalogue_settings()
    app = create_app(settings=settings, engine=engine)

    owns_read_engines = read_engines is None

    if read_engines is None:
        urls = (
            settings.read_database_urls
            if isinstance(settings, CatalogueSettings)
            else []
        )
        read_engines = [create_replica_engine(url) for url in urls]

    app.state.read_router = (
        ReadRouter.from_engines(read_engines) if read_engines else None
    )

    original_lifespan = app.router.lifespan_context

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        if application.state.engine is not None:
            CatalogueBase.metadata.create_all(
                bind=application.state.engine
            )
            check_schema(application.state.engine, CatalogueBase.metadata)

        async with original_lifespan(application):
            yield

        if owns_read_engines:
            for read_engine in read_engines:
                read_engine.dispose()

    app.router.lifespan_context = lifespan

    app.include_router(router)

    return app


app = create_catalogue_app()
