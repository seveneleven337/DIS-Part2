from datetime import timedelta
from uuid import uuid4

from sqlalchemy import select

from backend.campus.models import CopyStatus, Loan, LoanStatus
from campus_helpers import (
    auth_headers,
    borrow,
    get_copy_status,
    insert_copy,
    use_fake_users_client,
)


def give_back(client, barcode, headers):
    return client.post(
        "/api/campus/returns",
        json={"barcode": barcode},
        headers=headers,
    )


def librarian(client, campus="A"):
    return auth_headers(client, "librarian", campus=campus)


def test_local_return_closes_loan_and_frees_copy(campus_client):
    use_fake_users_client(campus_client)
    physical_copy = insert_copy(campus_client, barcode="A-000001")
    user_id = uuid4()
    headers = librarian(campus_client)

    loan_id = borrow(campus_client, "A-000001", user_id, headers).json()["id"]

    response = give_back(campus_client, " a-000001", headers)

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == loan_id
    assert body["user_id"] == str(user_id)
    assert body["status"] == "RETURNED"
    assert body["returned_at"] is not None
    assert body["returned_at_campus"] == "A"

    assert get_copy_status(campus_client, physical_copy.id) == CopyStatus.AVAILABLE

    with campus_client.app.state.session_factory() as session:
        loan = session.scalars(select(Loan)).one()
        assert loan.status == LoanStatus.RETURNED
        assert loan.returned_at >= loan.loaned_at


def test_returned_copy_can_be_borrowed_again(campus_client):
    use_fake_users_client(campus_client)
    insert_copy(campus_client, barcode="A-000001")
    headers = librarian(campus_client)

    assert borrow(campus_client, "A-000001", uuid4(), headers).status_code == 201
    assert give_back(campus_client, "A-000001", headers).status_code == 200
    assert borrow(campus_client, "A-000001", uuid4(), headers).status_code == 201

    with campus_client.app.state.session_factory() as session:
        loans = session.scalars(select(Loan)).all()

    assert sorted(loan.status for loan in loans) == [
        LoanStatus.ACTIVE,
        LoanStatus.RETURNED,
    ]


def test_returning_twice_is_409(campus_client):
    use_fake_users_client(campus_client)
    insert_copy(campus_client, barcode="A-000001")
    headers = librarian(campus_client)

    borrow(campus_client, "A-000001", uuid4(), headers)

    first = give_back(campus_client, "A-000001", headers)
    second = give_back(campus_client, "A-000001", headers)

    assert first.status_code == 200
    assert second.status_code == 409


def test_returning_copy_that_is_not_on_loan_is_409(campus_client):
    physical_copy = insert_copy(campus_client, barcode="A-000001")

    response = give_back(campus_client, "A-000001", librarian(campus_client))

    assert response.status_code == 409
    assert get_copy_status(campus_client, physical_copy.id) == CopyStatus.AVAILABLE


def test_return_of_unknown_barcode_is_404(campus_client):
    response = give_back(campus_client, "A-424242", librarian(campus_client))

    assert response.status_code == 404


def test_return_of_malformed_barcode_is_404(campus_client):
    response = give_back(campus_client, "garbage", librarian(campus_client))

    assert response.status_code == 404


def test_admin_can_process_return(campus_client):
    use_fake_users_client(campus_client)
    insert_copy(campus_client, barcode="A-000001")
    borrow(campus_client, "A-000001", uuid4(), librarian(campus_client))

    response = give_back(
        campus_client,
        "A-000001",
        auth_headers(campus_client, "admin"),
    )

    assert response.status_code == 200


def test_librarian_of_other_campus_cannot_process_return_here(campus_client):
    response = give_back(
        campus_client,
        "A-000001",
        librarian(campus_client, campus="C"),
    )

    assert response.status_code == 403


def test_student_cannot_process_return(campus_client):
    response = give_back(
        campus_client,
        "A-000001",
        auth_headers(campus_client, "student", campus="A"),
    )

    assert response.status_code == 403


def test_return_requires_authentication(campus_client):
    response = campus_client.post(
        "/api/campus/returns",
        json={"barcode": "A-000001"},
    )

    assert response.status_code == 401


def test_return_time_is_never_before_loan_time(campus_client):
    """Clock skew guard: a hand-in time earlier than the loan is clamped."""
    from backend.campus.services import close_open_loan, lock_copy_by_barcode

    use_fake_users_client(campus_client)
    insert_copy(campus_client, barcode="A-000001")
    borrow(campus_client, "A-000001", uuid4(), librarian(campus_client))

    with campus_client.app.state.session_factory() as session:
        physical_copy = lock_copy_by_barcode(session, "A-000001")
        loan = session.scalars(select(Loan)).one()
        too_early = loan.loaned_at - timedelta(hours=1)

        closed = close_open_loan(
            session,
            physical_copy,
            returned_at=too_early,
            returned_at_campus="A",
            copy_status_after=CopyStatus.AVAILABLE,
        )
        session.commit()

        assert closed.returned_at.replace(tzinfo=None) == loan.loaned_at.replace(
            tzinfo=None
        )
