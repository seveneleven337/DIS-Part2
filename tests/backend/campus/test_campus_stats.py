"""GET /api/campus/stats: counts for the admin view."""

from datetime import timedelta
from uuid import uuid4

import pytest

from backend.campus.models import CopyStatus, Loan
from backend.campus.services import utc_now
from campus_helpers import auth_headers, borrow, insert_copy, use_fake_users_client


def test_stats_count_copies_and_loans(campus_client):
    client = campus_client
    use_fake_users_client(client)
    librarian = auth_headers(client, "librarian", campus="A")

    for n in range(3):
        insert_copy(client, barcode=f"A-00000{n + 1}")
    insert_copy(client, barcode="A-000009", status=CopyStatus.LOST)
    assert borrow(client, "A-000001", uuid4(), librarian).status_code == 201
    assert borrow(client, "A-000002", uuid4(), librarian).status_code == 201

    # Make one of the loans overdue.
    with client.app.state.session_factory() as session:
        loan = session.query(Loan).first()
        loan.loaned_at = utc_now() - timedelta(days=20)
        loan.due_at = utc_now() - timedelta(days=6)
        session.commit()

    response = client.get("/api/campus/stats", headers=librarian)

    assert response.status_code == 200
    stats = response.json()
    assert stats["campus_id"] == "A"
    assert stats["copies_total"] == 4
    assert stats["copies_by_status"] == {"AVAILABLE": 1, "LOANED": 2, "LOST": 1}
    assert stats["loans_open"] == 2
    assert stats["loans_overdue"] == 1
    # Each borrow and each new copy queued events for the two other campuses.
    assert stats["events_not_yet_sent"] > 0
    assert stats["transfers_open"] == 0


@pytest.mark.parametrize(
    ("role", "campus", "expected"),
    [("admin", None, 200), ("librarian", "A", 200), ("librarian", "B", 403), ("student", None, 403)],
)
def test_stats_are_for_staff_of_this_campus(campus_client, role, campus, expected):
    response = campus_client.get("/api/campus/stats", headers=auth_headers(campus_client, role, campus=campus))

    assert response.status_code == expected
