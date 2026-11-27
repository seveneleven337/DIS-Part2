import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from backend.campus.config import CampusSettings
from backend.campus.main import create_campus_app
from backend.campus.models import CampusBase


@pytest.fixture
def database_engine():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    yield engine

    engine.dispose()


@pytest.mark.parametrize(
    ("campus_id", "expected_service"),
    [
        ("A", "campus-a-api"),
        ("B", "campus-b-api"),
        ("C", "campus-c-api"),
    ],
)
def test_campus_identity(
    campus_id,
    expected_service,
    database_engine,
):
    settings = CampusSettings(
        campus_id=campus_id,
        service_name=expected_service,
        database_url="sqlite://",
    )

    app = create_campus_app(
        settings=settings,
        engine=database_engine,
    )

    with TestClient(app) as client:
        response = client.get("/api/campus/info")

    assert response.status_code == 200
    assert response.json() == {
        "campus_id": campus_id,
        "service": expected_service,
    }


@pytest.mark.parametrize(
    "invalid_campus_id",
    ["D", "X", "campus-a", "", "1"],
)
def test_invalid_campus_id_is_rejected(invalid_campus_id):
    with pytest.raises(ValidationError):
        CampusSettings(campus_id=invalid_campus_id)


def test_default_campus_id():
    settings = CampusSettings()

    assert settings.campus_id == "A"


def test_live_health_check(database_engine):
    settings = CampusSettings(
        campus_id="A",
        database_url="sqlite://",
    )

    app = create_campus_app(
        settings=settings,
        engine=database_engine,
    )

    with TestClient(app) as client:
        response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {
        "status": "alive",
        "service": "campus-api",
    }


def test_ready_health_check_with_database(database_engine):
    settings = CampusSettings(
        campus_id="B",
        service_name="campus-b-api",
        database_url="sqlite://",
    )

    app = create_campus_app(
        settings=settings,
        engine=database_engine,
    )

    with TestClient(app) as client:
        response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "database": "available",
    }


def test_ready_health_check_without_database():
    settings = CampusSettings(
        campus_id="C",
        service_name="campus-c-api",
    )

    app = create_campus_app(settings=settings)

    with TestClient(app) as client:
        response = client.get("/health/ready")

    assert response.status_code == 503


def test_database_engine_and_session_factory_are_injected(
    database_engine,
):
    settings = CampusSettings(
        campus_id="A",
        database_url="sqlite://",
    )

    app = create_campus_app(
        settings=settings,
        engine=database_engine,
    )

    assert app.state.engine is database_engine
    assert app.state.session_factory is not None


def test_campus_base_registers_physical_copies_table():
    assert "physical_copies" in CampusBase.metadata.tables
