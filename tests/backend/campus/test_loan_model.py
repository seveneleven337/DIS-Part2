from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.campus.models import (
    CampusBase,
    CopyStatus,
    Loan,
    LoanStatus,
    PhysicalCopy,
)


NOW = datetime(2026, 1, 10, 12, 0, tzinfo=timezone.utc)


@pytest.fixture
def session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    CampusBase.metadata.create_all(bind=engine)

    with Session(engine) as db_session:
        yield db_session

    engine.dispose()


@pytest.fixture
def physical_copy(session):
    item = PhysicalCopy(
        catalogue_book_id=uuid4(),
        barcode="A-000001",
        status=CopyStatus.LOANED,
    )
    session.add(item)
    session.commit()

    return item


def make_loan(copy_id, **overrides):
    values = {
        "user_id": uuid4(),
        "copy_id": copy_id,
        "loaned_at": NOW,
        "due_at": NOW + timedelta(days=14),
    }
    values.update(overrides)

    return Loan(**values)


def test_loans_table_has_expected_columns(session):
    columns = {
        column["name"]
        for column in inspect(session.get_bind()).get_columns("loans")
    }

    assert columns == {
        "id",
        "user_id",
        "copy_id",
        "loaned_at",
        "due_at",
        "returned_at",
        "returned_at_campus",
        "status",
    }


def test_open_loan_index_is_partial_and_unique(session):
    indexes = {
        index["name"]: index
        for index in inspect(session.get_bind()).get_indexes("loans")
    }

    assert indexes["uq_loans_copy_open"]["unique"] == 1

    table = CampusBase.metadata.tables["loans"]
    index = next(i for i in table.indexes if i.name == "uq_loans_copy_open")

    assert str(index.dialect_options["postgresql"]["where"]) == (
        "returned_at IS NULL"
    )
    assert str(index.dialect_options["sqlite"]["where"]) == (
        "returned_at IS NULL"
    )


def test_loan_defaults_to_active(session, physical_copy):
    loan = make_loan(physical_copy.id)
    session.add(loan)
    session.commit()
    session.refresh(loan)

    assert loan.id is not None
    assert loan.status == LoanStatus.ACTIVE
    assert loan.returned_at is None
    assert loan.returned_at_campus is None


def test_copy_cannot_have_two_open_loans(session, physical_copy):
    session.add(make_loan(physical_copy.id))
    session.commit()

    session.add(make_loan(physical_copy.id))

    with pytest.raises(IntegrityError):
        session.commit()


def test_copy_can_have_many_closed_loans_and_one_open(session, physical_copy):
    for days in (1, 2):
        session.add(
            make_loan(
                physical_copy.id,
                returned_at=NOW + timedelta(days=days),
                returned_at_campus="B",
                status=LoanStatus.RETURNED,
            )
        )
    session.add(make_loan(physical_copy.id))

    session.commit()

    assert session.query(Loan).count() == 3


def test_returned_loan_must_have_returned_at(session, physical_copy):
    session.add(make_loan(physical_copy.id, status=LoanStatus.RETURNED))

    with pytest.raises(IntegrityError):
        session.commit()


def test_active_loan_cannot_have_returned_at(session, physical_copy):
    session.add(make_loan(physical_copy.id, returned_at=NOW))

    with pytest.raises(IntegrityError):
        session.commit()


def test_due_date_must_be_after_loan_date(session, physical_copy):
    session.add(make_loan(physical_copy.id, due_at=NOW))

    with pytest.raises(IntegrityError):
        session.commit()


def test_returned_at_campus_must_be_known(session, physical_copy):
    session.add(
        make_loan(
            physical_copy.id,
            returned_at=NOW,
            returned_at_campus="Z",
            status=LoanStatus.RETURNED,
        )
    )

    with pytest.raises(IntegrityError):
        session.commit()


def test_loan_stores_no_personal_data():
    columns = set(CampusBase.metadata.tables["loans"].columns.keys())

    assert not columns & {"email", "name", "first_name", "last_name"}
