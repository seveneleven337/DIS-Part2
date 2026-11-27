from fastapi.testclient import TestClient
from sqlalchemy import Engine

from library_backend.application import create_app
from library_backend.config import Settings
from library_backend.database import create_database_engine


def test_liveness_endpoint():
    app = create_app(
        settings=Settings(service_name="test-api"),
    )

    with TestClient(app) as client:
        response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {
        "status": "alive",
        "service": "test-api",
    }


def test_readiness_returns_503_without_database():
    app = create_app(settings=Settings())

    with TestClient(app) as client:
        response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "Database connection is not configured."
    )


def test_readiness_checks_database_connection(tmp_path):
    database_path = tmp_path / "health.db"
    engine: Engine = create_database_engine(
        f"sqlite:///{database_path}"
    )

    app = create_app(
        settings=Settings(service_name="test-api"),
        engine=engine,
    )

    try:
        with TestClient(app) as client:
            response = client.get("/health/ready")

        assert response.status_code == 200
        assert response.json() == {
            "status": "ready",
            "database": "available",
        }
    finally:
        engine.dispose()
