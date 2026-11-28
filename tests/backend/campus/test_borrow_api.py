from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import event, select

from backend.campus.clients import UsersApiRejectedError
from backend.campus.models import CopyStatus, Loan, LoanStatus
from campus_helpers import (
    FakeUsersClient,
    auth_headers,
    borrow,
    get_copy_status,
    insert_copy,
    unknown_user,
    use_fake_users_client,
    users_api_down,
)


def librarian(client, campus="A"):
    return auth_headers(client, "librarian", campus=campus)


def loan_count(client) -> int:
    with client.app.state.session_factory() as session:
        return len(session.scalars(select(Loan)).all())


def test_librarian_borrows_available_copy(campus_client):
    fake = use_fake_users_client(campus_client)
    physical_copy = insert_copy(campus_client, barcode="A-000001")
    user_id = uuid4()
    headers = librarian(campus_client)

    response = borrow(campus_client, " a-000001 ", user_id, headers)

    assert response.status_code == 201
    body = response.json()
    assert body["user_id"] == str(user_id)
    assert body["copy_id"] == str(physical_copy.id)
    assert body["barcode"] == "A-000001"
    assert body["catalogue_book_id"] == str(physical_copy.catalogue_book_id)
    assert body["status"] == "ACTIVE"
    assert body["returned_at"] is None
    assert body["returned_at_campus"] is None

    assert get_copy_status(campus_client, physical_copy.id) == CopyStatus.LOANED

    with campus_client.app.state.session_factory() as session:
        loan = session.scalars(select(Loan)).one()
        assert loan.due_at - loan.loaned_at == timedelta(days=14)
        assert loan.status == LoanStatus.ACTIVE

    # The librarian's own token is forwarded to the Users API.
    forwarded_token = headers["Authorization"].removeprefix("Bearer ")
    assert fake.calls == [(user_id, forwarded_token)]


def test_loan_period_comes_from_settings(campus_client_factory):
    client = campus_client_factory("B", loan_period_days=7)
    use_fake_users_client(client)
    insert_copy(client, barcode="B-000001")

    response = borrow(client, "B-000001", uuid4(), librarian(client, "B"))

    assert response.status_code == 201

    with client.app.state.session_factory() as session:
        loan = session.scalars(select(Loan)).one()
        assert loan.due_at - loan.loaned_at == timedelta(days=7)


def test_admin_can_borrow_at_any_campus(campus_client_factory):
    client = campus_client_factory("C")
    use_fake_users_client(client)
    insert_copy(client, barcode="C-000001")

    response = borrow(client, "C-000001", uuid4(), auth_headers(client, "admin"))

    assert response.status_code == 201


def test_eligibility_is_checked_before_any_database_transaction(campus_client):
    fake = use_fake_users_client(campus_client)
    insert_copy(campus_client, barcode="A-000001")

    engine = campus_client.app.state.engine

    def on_begin(_connection):
        fake.events.append("db-begin")

    event.listen(engine, "begin", on_begin)

    try:
        response = borrow(
            campus_client,
            "A-000001",
            uuid4(),
            librarian(campus_client),
        )
    finally:
        event.remove(engine, "begin", on_begin)

    assert response.status_code == 201
    assert fake.events[0] == "eligibility"
    assert "db-begin" in fake.events


def test_users_api_down_refuses_loan_with_503(campus_client):
    fake = use_fake_users_client(campus_client, users_api_down())
    physical_copy = insert_copy(campus_client, barcode="A-000001")

    engine = campus_client.app.state.engine

    def on_begin(_connection):
        fake.events.append("db-begin")

    event.listen(engine, "begin", on_begin)

    try:
        response = borrow(
            campus_client,
            "A-000001",
            uuid4(),
            librarian(campus_client),
        )
    finally:
        event.remove(engine, "begin", on_begin)

    assert response.status_code == 503
    assert "db-begin" not in fake.events
    assert get_copy_status(campus_client, physical_copy.id) == CopyStatus.AVAILABLE
    assert loan_count(campus_client) == 0


def test_inactive_user_cannot_borrow(campus_client):
    use_fake_users_client(campus_client, FakeUsersClient(active=False))
    physical_copy = insert_copy(campus_client, barcode="A-000001")

    response = borrow(campus_client, "A-000001", uuid4(), librarian(campus_client))

    assert response.status_code == 403
    assert get_copy_status(campus_client, physical_copy.id) == CopyStatus.AVAILABLE
    assert loan_count(campus_client) == 0


def test_unknown_user_cannot_borrow(campus_client):
    use_fake_users_client(campus_client, unknown_user())
    insert_copy(campus_client, barcode="A-000001")

    response = borrow(campus_client, "A-000001", uuid4(), librarian(campus_client))

    assert response.status_code == 404
    assert loan_count(campus_client) == 0


def test_users_api_rejecting_librarian_token_is_403(campus_client):
    use_fake_users_client(
        campus_client,
        FakeUsersClient(error=UsersApiRejectedError("no")),
    )
    insert_copy(campus_client, barcode="A-000001")

    response = borrow(campus_client, "A-000001", uuid4(), librarian(campus_client))

    assert response.status_code == 403


def test_already_loaned_copy_returns_409(campus_client):
    use_fake_users_client(campus_client)
    insert_copy(campus_client, barcode="A-000001")
    headers = librarian(campus_client)

    first = borrow(campus_client, "A-000001", uuid4(), headers)
    second = borrow(campus_client, "A-000001", uuid4(), headers)

    assert first.status_code == 201
    assert second.status_code == 409
    assert loan_count(campus_client) == 1


@pytest.mark.parametrize(
    "copy_status",
    [
        CopyStatus.IN_TRANSIT,
        CopyStatus.RESERVED,
        CopyStatus.MAINTENANCE,
        CopyStatus.LOST,
        CopyStatus.WITHDRAWN,
    ],
)
def test_unavailable_copy_returns_409(campus_client, copy_status):
    use_fake_users_client(campus_client)
    insert_copy(campus_client, barcode="A-000001", status=copy_status)

    response = borrow(campus_client, "A-000001", uuid4(), librarian(campus_client))

    assert response.status_code == 409
    assert loan_count(campus_client) == 0


def test_open_loan_index_blocks_second_loan_even_if_status_is_stale(
    campus_client,
):
    """If the copy row says AVAILABLE but an open loan exists, the
    partial unique index still refuses the second loan."""
    use_fake_users_client(campus_client)
    physical_copy = insert_copy(campus_client, barcode="A-000001")

    with campus_client.app.state.session_factory() as session:
        loaned_at = physical_copy.created_at
        session.add(
            Loan(
                user_id=uuid4(),
                copy_id=physical_copy.id,
                loaned_at=loaned_at,
                due_at=loaned_at + timedelta(days=1),
            )
        )
        session.commit()

    response = borrow(campus_client, "A-000001", uuid4(), librarian(campus_client))

    assert response.status_code == 409
    assert loan_count(campus_client) == 1
    assert get_copy_status(campus_client, physical_copy.id) == CopyStatus.AVAILABLE


def test_unknown_barcode_returns_404(campus_client):
    use_fake_users_client(campus_client)

    response = borrow(campus_client, "A-999999", uuid4(), librarian(campus_client))

    assert response.status_code == 404


def test_malformed_barcode_returns_404_without_calling_users_api(campus_client):
    fake = use_fake_users_client(campus_client)

    response = borrow(campus_client, "nope", uuid4(), librarian(campus_client))

    assert response.status_code == 404
    assert fake.calls == []


def test_copy_of_other_campus_cannot_be_borrowed_here(campus_client):
    fake = use_fake_users_client(campus_client)

    response = borrow(campus_client, "B-000001", uuid4(), librarian(campus_client))

    assert response.status_code == 409
    assert "campus B" in response.json()["detail"]
    assert fake.calls == []


def test_librarian_of_other_campus_cannot_borrow_here(campus_client):
    fake = use_fake_users_client(campus_client)
    insert_copy(campus_client, barcode="A-000001")

    response = borrow(
        campus_client,
        "A-000001",
        uuid4(),
        librarian(campus_client, campus="B"),
    )

    assert response.status_code == 403
    assert fake.calls == []


def test_student_cannot_lend_copies(campus_client):
    use_fake_users_client(campus_client)
    insert_copy(campus_client, barcode="A-000001")

    response = borrow(
        campus_client,
        "A-000001",
        uuid4(),
        auth_headers(campus_client, "student", campus="A"),
    )

    assert response.status_code == 403


def test_borrow_requires_authentication(campus_client):
    response = campus_client.post(
        "/api/campus/loans",
        json={"barcode": "A-000001", "user_id": str(uuid4())},
    )

    assert response.status_code == 401
