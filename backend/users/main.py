from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI

from library_backend.application import create_app
from library_backend.users.models import Base
from backend.users.routes import admin_router, router


def create_users_app(
    settings=None,
    engine=None,
) -> FastAPI:
    """Create the central users API application."""
    app = create_app(settings=settings, engine=engine)

    original_lifespan = app.router.lifespan_context

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        if application.state.engine is not None:
            Base.metadata.create_all(bind=application.state.engine)

        async with original_lifespan(application):
            yield

    app.router.lifespan_context = lifespan

    app.include_router(router)
    app.include_router(admin_router)

    return app


app = create_users_app()
