from fastapi import FastAPI

from library_backend.application import create_app

from backend.campus.config import (
    CampusSettings,
    get_campus_settings,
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

    app.include_router(router)

    return app


app = create_campus_app()
