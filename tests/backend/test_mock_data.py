"""The mock data plan and the per-service seed commands."""

from collections import Counter

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from library_backend import mock_data
from library_backend.users.models import Base as UsersBase, User
from backend.campus.models import CampusBase, Loan, PhysicalCopy, RemoteAvailability
from backend.campus.seed import SeedConflictError, seed_campus
from backend.catalogue.models import Book, CatalogueBase
from backend.catalogue.seed import seed_books
from backend.users.seed import DEMO_ACCOUNTS, seed_users


@pytest.fixture
def small_plan(monkeypatch):
    """Shrink the plan so the seed tests stay fast; the shape stays the same."""
    monkeypatch.setattr(mock_data, "USER_COUNT", 300)
    monkeypatch.setattr(mock_data, "BOOK_COUNT", 400)
    monkeypatch.setattr(mock_data, "COPIES_PER_CAMPUS", {"A": 500, "B": 300, "C": 200})
    monkeypatch.setattr(mock_data, "HISTORY_LOANS_PER_CAMPUS", {"A": 900, "B": 500, "C": 300})
    monkeypatch.setattr(mock_data, "OPEN_LOANS_PER_CAMPUS", {"A": 60, "B": 40, "C": 20})

    for cached in (mock_data.users, mock_data.books, mock_data.campus_data):
        cached.cache_clear()

    yield

    for cached in (mock_data.users, mock_data.books, mock_data.campus_data):
        cached.cache_clear()


def sqlite_session(base):
    engine = create_engine("sqlite://", poolclass=StaticPool)
    base.metadata.create_all(engine)

    return Session(engine)


def test_full_plan_has_the_promised_size():
    users = mock_data.users()
    roles = Counter(user.role for user in users)

    assert len(users) == 6000
    assert roles["admin"] == 5
    assert roles["librarian"] == 45
    assert len(mock_data.books()) == 20_000

    copies = sum(len(mock_data.campus_data(c).copies) for c in mock_data.CAMPUSES)
    loans = [loan for c in mock_data.CAMPUSES for loan in mock_data.campus_data(c).loans]
    open_loans = [loan for loan in loans if loan.returned_at is None]
    overdue = [loan for loan in open_loans if loan.due_at < mock_data.NOW]

    assert copies == 50_000
    assert 110_000 < len(loans) < 125_000
    assert len(open_loans) == 6000
    assert 200 < len(overdue) < 400


def test_plan_is_the_same_every_time(small_plan):
    first = (mock_data.users()[-1], mock_data.books()[-1], mock_data.campus_data("B").loans[-1])

    for cached in (mock_data.users, mock_data.books, mock_data.campus_data):
        cached.cache_clear()

    assert (mock_data.users()[-1], mock_data.books()[-1], mock_data.campus_data("B").loans[-1]) == first


def test_plan_is_internally_consistent(small_plan):
    users = {user.id: user for user in mock_data.users()}
    demo_id = mock_data.demo_account_id(mock_data.DEMO_LOAN_STUDENT)
    users[demo_id] = mock_data.MockUser(demo_id, mock_data.DEMO_LOAN_STUDENT, "student", "A", True)
    book_ids = {book.id for book in mock_data.books()}

    assert len({user.email for user in users.values()}) == len(users)
    assert all(user.campus_id for user in users.values() if user.role == "librarian")
    assert len({book.isbn for book in mock_data.books()}) == len(book_ids)

    for campus in mock_data.CAMPUSES:
        data = mock_data.campus_data(campus)
        copies = {copy.id: copy for copy in data.copies}
        open_loans = [loan for loan in data.loans if loan.returned_at is None]

        assert all(copy.barcode.startswith(f"{campus}-") for copy in copies.values())
        assert all(copy.book_id in book_ids for copy in copies.values())
        # One open loan per copy, and exactly the LOANED copies have one.
        assert len({loan.copy_id for loan in open_loans}) == len(open_loans)
        assert {loan.copy_id for loan in open_loans} == {
            copy.id for copy in copies.values() if copy.status == "LOANED"
        }
        # Loans go to existing, active students.
        assert all(users[loan.user_id].role == "student" for loan in data.loans)
        assert all(users[loan.user_id].is_active for loan in open_loans)
        assert all(
            loan.returned_at > loan.loaned_at for loan in data.loans if loan.returned_at
        )


def test_isbns_have_valid_check_digits():
    for book in mock_data.books()[:200]:
        digits = [int(d) for d in book.isbn]
        assert len(digits) == 13
        assert sum(d * (1 if i % 2 == 0 else 3) for i, d in enumerate(digits)) % 10 == 0


def test_demo_student_has_open_loans_at_every_campus():
    demo = mock_data.demo_account_id(mock_data.DEMO_LOAN_STUDENT)

    for campus in mock_data.CAMPUSES:
        assert any(
            loan.user_id == demo and loan.returned_at is None
            for loan in mock_data.campus_data(campus).loans
        )

    for campus in mock_data.CAMPUSES:
        history = [
            loan for loan in mock_data.campus_data(campus).loans
            if loan.user_id == demo and loan.returned_at is not None
        ]
        assert len(history) == 3

    overdue_at_c = [
        loan for loan in mock_data.campus_data("C").loans
        if loan.user_id == demo and loan.returned_at is None and loan.due_at < mock_data.NOW
    ]
    assert overdue_at_c


def test_seed_users_inserts_once(small_plan):
    expected = 300 + len(DEMO_ACCOUNTS)

    with sqlite_session(UsersBase) as session:
        assert seed_users(session, "fake-seed-password") == expected
        assert seed_users(session, "fake-seed-password") == 0
        assert session.scalar(select(func.count()).select_from(User)) == expected
        assert session.scalar(select(User.role).where(User.email == mock_data.DEMO_ADMIN)) == "admin"

        for account in DEMO_ACCOUNTS:
            user = session.scalar(select(User).where(User.email == account["email"]))
            assert (user.role, user.campus_id) == (account["role"], account["campus_id"])


def test_seed_books_inserts_once(small_plan):
    with sqlite_session(CatalogueBase) as session:
        assert seed_books(session) == 400
        assert seed_books(session) == 0
        assert session.scalar(select(func.count()).select_from(Book)) == 400


def test_seed_campus_inserts_own_data_and_hints_about_others(small_plan):
    with sqlite_session(CampusBase) as session:
        counts = seed_campus(session, "B")

        assert counts["copies"] == 300
        assert counts["remote copies"] == 500 + 200
        assert seed_campus(session, "B") == {}

        assert session.scalar(select(func.count()).select_from(PhysicalCopy)) == 300
        assert session.scalar(select(func.count()).select_from(Loan)) == counts["loans"]
        assert set(session.scalars(select(RemoteAvailability.campus_id).distinct())) == {"A", "C"}
        loaned = session.scalar(
            select(func.count()).select_from(PhysicalCopy).where(PhysicalCopy.status == "LOANED")
        )
        assert loaned == 40


def test_seed_campus_refuses_when_other_copies_exist(small_plan):
    with sqlite_session(CampusBase) as session:
        session.add(PhysicalCopy(catalogue_book_id=mock_data.books()[0].id, barcode="A-000001"))
        session.commit()

        with pytest.raises(SeedConflictError):
            seed_campus(session, "A")
