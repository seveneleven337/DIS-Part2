from fastapi import FastAPI

from library_backend.application import create_app
from library_backend.users.models import Base
from backend.users.routes import router


def create_users_app(
    settings=None,
    engine=None,
) -> FastAPI:
    """Create the central users API application."""
    app = create_app(settings=settings, engine=engine)
    app.include_router(router)

    @app.on_event("startup")
    def initialize_database() -> None:
        if app.state.engine is not None:
            Base.metadata.create_all(bind=app.state.engine)

    return app


app = create_users_app()
