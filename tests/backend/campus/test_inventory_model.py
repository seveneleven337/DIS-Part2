from datetime import date
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect
from sqlalchemy.exc import IntegrityError, StatementError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.campus.config import CampusSettings
from backend.campus.main import create_campus_app
from backend.campus.models import (
    CampusBase,
    CopyStatus,
    PhysicalCopy,
)


@pytest.fixture
def database_engine():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    CampusBase.metadata.create_all(bind=engine)

    yield engine

    engine.dispose()


def create_physical_copy(
    barcode="CAMPUS-A-000001",
    catalogue_book_id=None,
    status=CopyStatus.AVAILABLE,
):
    return PhysicalCopy(
        catalogue_book_id=catalogue_book_id or uuid4(),
        barcode=barcode,
        status=status,
        shelf_location="A-01-02",
        acquired_at=date(2025, 1, 15),
    )


def test_physical_copies_table_exists(database_engine):
    inspector = inspect(database_engine)

    assert "physical_copies" in inspector.get_table_names()


def test_physical_copy_has_expected_columns(database_engine):
    inspector = inspect(database_engine)

    columns = {
        column["name"]
        for column in inspector.get_columns("physical_copies")
    }

    assert columns == {
        "id",
        "catalogue_book_id",
        "barcode",
        "status",
        "shelf_location",
        "acquired_at",
        "availability_version",
        "created_at",
        "updated_at",
    }


def test_physical_copy_can_be_persisted(database_engine):
    physical_copy = create_physical_copy()

    with Session(database_engine) as session:
        session.add(physical_copy)
        session.commit()
        session.refresh(physical_copy)

        assert physical_copy.id is not None
        assert physical_copy.barcode == "CAMPUS-A-000001"
        assert physical_copy.status == CopyStatus.AVAILABLE
        assert physical_copy.catalogue_book_id is not None
        assert physical_copy.created_at is not None
        assert physical_copy.updated_at is not None


def test_physical_copy_defaults_to_available(database_engine):
    physical_copy = PhysicalCopy(
        catalogue_book_id=uuid4(),
        barcode="CAMPUS-A-000002",
    )

    with Session(database_engine) as session:
        session.add(physical_copy)
        session.commit()
        session.refresh(physical_copy)

        assert physical_copy.status == CopyStatus.AVAILABLE


def test_barcode_must_be_unique_within_campus(database_engine):
    first_copy = create_physical_copy(
        barcode="CAMPUS-A-000003",
    )
    second_copy = create_physical_copy(
        barcode="CAMPUS-A-000003",
    )

    with Session(database_engine) as session:
        session.add(first_copy)
        session.commit()

        session.add(second_copy)

        with pytest.raises(IntegrityError):
            session.commit()

        session.rollback()


def test_empty_barcode_is_rejected(database_engine):
    physical_copy = create_physical_copy(barcode="   ")

    with Session(database_engine) as session:
        session.add(physical_copy)

        with pytest.raises(IntegrityError):
            session.commit()

        session.rollback()


def test_invalid_copy_status_is_rejected(database_engine):
    physical_copy = create_physical_copy(
        barcode="CAMPUS-A-000004",
        status="INVALID",
    )

    with Session(database_engine) as session:
        session.add(physical_copy)

        with pytest.raises(StatementError):
            session.commit()

        session.rollback()


@pytest.mark.parametrize(
    "status",
    [
        CopyStatus.AVAILABLE,
        CopyStatus.LOANED,
        CopyStatus.IN_TRANSIT,
        CopyStatus.RESERVED,
        CopyStatus.MAINTENANCE,
        CopyStatus.LOST,
        CopyStatus.WITHDRAWN,
        CopyStatus.TRANSFERRED,
    ],
)
def test_all_defined_copy_statuses_can_be_persisted(
    database_engine,
    status,
):
    physical_copy = create_physical_copy(
        barcode=f"CAMPUS-A-{status.value}",
        status=status,
    )

    with Session(database_engine) as session:
        session.add(physical_copy)
        session.commit()
        session.refresh(physical_copy)

        assert physical_copy.status == status


def test_catalogue_book_reference_is_not_a_database_foreign_key(
    database_engine,
):
    inspector = inspect(database_engine)

    foreign_keys = inspector.get_foreign_keys("physical_copies")

    assert foreign_keys == []


def test_inventory_indexes_exist(database_engine):
    inspector = inspect(database_engine)

    indexes = {
        index["name"]
        for index in inspector.get_indexes("physical_copies")
    }

    assert "ix_physical_copies_catalogue_book_status" in indexes
    assert "ix_physical_copies_status" in indexes


def test_campus_startup_creates_inventory_table(database_engine):
    CampusBase.metadata.drop_all(bind=database_engine)

    settings = CampusSettings(
        campus_id="A",
        database_url="sqlite://",
    )

    app = create_campus_app(
        settings=settings,
        engine=database_engine,
    )

    with TestClient(app):
        inspector = inspect(database_engine)

        assert "physical_copies" in inspector.get_table_names()


def test_copy_status_values_are_complete():
    assert {status.value for status in CopyStatus} == {
        "AVAILABLE",
        "LOANED",
        "IN_TRANSIT",
        "RESERVED",
        "MAINTENANCE",
        "LOST",
        "WITHDRAWN",
        "TRANSFERRED",
    }
