from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI

from library_backend.application import create_app
from backend.catalogue.models import CatalogueBase
from backend.catalogue.routes import router


def create_catalogue_app(
    settings=None,
    engine=None,
) -> FastAPI:
    """Create the global catalogue API application."""
    app = create_app(settings=settings, engine=engine)

    original_lifespan = app.router.lifespan_context

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        if application.state.engine is not None:
            CatalogueBase.metadata.create_all(
                bind=application.state.engine
            )

        async with original_lifespan(application):
            yield

    app.router.lifespan_context = lifespan

    app.include_router(router)

    return app


app = create_catalogue_app()
