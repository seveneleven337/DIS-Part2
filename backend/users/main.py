import os
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from sqlalchemy.orm import Session

from library_backend.application import create_app
from library_backend.database import check_schema
from library_backend.users.models import Base
from backend.users.routes import admin_router, router
from backend.users.seed import DEMO_PASSWORD, seed_users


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
            check_schema(application.state.engine, Base.metadata)

            if os.getenv("SERVICE_NAME") == "users-api":
                with Session(application.state.engine) as session:
                    inserted = seed_users(session, DEMO_PASSWORD)

                print(
                    f"Users demo seed completed: {inserted} users inserted."
                )

        async with original_lifespan(application):
            yield

    app.router.lifespan_context = lifespan

    app.include_router(router)
    app.include_router(admin_router)

    return app


app = create_users_app()
