from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI

from library_backend.application import create_app

from backend.campus.config import (
    CampusSettings,
    get_campus_settings,
)
from backend.campus.models import CampusBase
from backend.campus.routes import router


def create_campus_app(
    settings: CampusSettings | None = None,
    engine=None,
) -> FastAPI:
    """Create a reusable application for an individual campus."""
    application_settings = settings or get_campus_settings()

    app = create_app(
        settings=application_settings,
        engine=engine,
    )

    original_lifespan = app.router.lifespan_context

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        if application.state.engine is not None:
            CampusBase.metadata.create_all(
                bind=application.state.engine
            )

        async with original_lifespan(application):
            yield

    app.router.lifespan_context = lifespan

    app.include_router(router)

    return app


app = create_campus_app()
