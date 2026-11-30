from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI

from library_backend.application import create_app
from library_backend.database import check_schema, get_db_session

from backend.campus.config import (
    CampusSettings,
    get_campus_settings,
)
from backend.campus.models import CampusBase
from backend.campus.rls import (
    apply_row_level_security,
    get_campus_db_session,
    install_rls_hook,
    make_system_session_factory,
)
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

    # Row-level security: request sessions carry the caller's role, and
    # background work (transfers) uses a "system" session factory.
    app.state.system_session_factory = None

    if app.state.session_factory is not None:
        install_rls_hook(app.state.session_factory)
        app.state.system_session_factory = make_system_session_factory(
            app.state.session_factory
        )

    app.dependency_overrides[get_db_session] = get_campus_db_session

    original_lifespan = app.router.lifespan_context

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        if application.state.engine is not None:
            CampusBase.metadata.create_all(
                bind=application.state.engine
            )
            check_schema(application.state.engine, CampusBase.metadata)
            apply_row_level_security(application.state.engine)

        async with original_lifespan(application):
            yield

    app.router.lifespan_context = lifespan

    app.include_router(router)

    return app


app = create_campus_app()
