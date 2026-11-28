from uuid import uuid4

import pytest

from campus_helpers import (
    auth_headers,
    borrow,
    insert_copy,
    use_fake_users_client,
)


@pytest.fixture
def loans_setup(campus_client):
    """Two students; alice has one open and one returned loan, bob one open."""
    use_fake_users_client(campus_client)
    staff = auth_headers(campus_client, "librarian", campus="A")
    alice, bob = uuid4(), uuid4()

    for number in (1, 2, 3):
        insert_copy(campus_client, barcode=f"A-00000{number}")

    borrow(campus_client, "A-000001", alice, staff)
    borrow(campus_client, "A-000002", alice, staff)
    campus_client.post(
        "/api/campus/returns",
        json={"barcode": "A-000002"},
        headers=staff,
    )
    borrow(campus_client, "A-000003", bob, staff)

    return campus_client, staff, alice, bob


def test_student_sees_only_own_loans(loans_setup):
    client, _, alice, _ = loans_setup

    response = client.get(
        "/api/campus/loans/me",
        headers=auth_headers(client, "student", user_id=alice),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    assert {item["user_id"] for item in body["items"]} == {str(alice)}
    assert {item["barcode"] for item in body["items"]} == {
        "A-000001",
        "A-000002",
    }


def test_my_loans_can_be_filtered_by_status(loans_setup):
    client, _, alice, _ = loans_setup

    body = client.get(
        "/api/campus/loans/me",
        params={"status": "ACTIVE"},
        headers=auth_headers(client, "student", user_id=alice),
    ).json()

    assert body["total"] == 1
    assert body["items"][0]["barcode"] == "A-000001"


def test_my_loans_empty_for_user_without_loans(loans_setup):
    client, *_ = loans_setup

    body = client.get(
        "/api/campus/loans/me",
        headers=auth_headers(client, "student"),
    ).json()

    assert body["total"] == 0
    assert body["items"] == []


def test_my_loans_requires_authentication(campus_client):
    assert campus_client.get("/api/campus/loans/me").status_code == 401


def test_my_loans_rejects_unknown_role(campus_client):
    response = campus_client.get(
        "/api/campus/loans/me",
        headers=auth_headers(campus_client, "visitor"),
    )

    assert response.status_code == 403


def test_librarian_lists_all_loans(loans_setup):
    client, staff, _, _ = loans_setup

    response = client.get("/api/campus/loans", headers=staff)

    assert response.status_code == 200
    assert response.json()["total"] == 3


def test_staff_can_filter_loans_by_user_and_status(loans_setup):
    client, staff, alice, bob = loans_setup

    by_user = client.get(
        "/api/campus/loans",
        params={"user_id": str(bob)},
        headers=staff,
    ).json()
    returned = client.get(
        "/api/campus/loans",
        params={"status": "RETURNED"},
        headers=staff,
    ).json()
    alice_active = client.get(
        "/api/campus/loans",
        params={"user_id": str(alice), "status": "ACTIVE"},
        headers=staff,
    ).json()

    assert by_user["total"] == 1
    assert by_user["items"][0]["user_id"] == str(bob)
    assert returned["total"] == 1
    assert returned["items"][0]["barcode"] == "A-000002"
    assert alice_active["total"] == 1
    assert alice_active["items"][0]["barcode"] == "A-000001"


def test_loan_list_is_paginated(loans_setup):
    client, staff, _, _ = loans_setup

    body = client.get(
        "/api/campus/loans",
        params={"page": 2, "page_size": 2},
        headers=staff,
    ).json()

    assert body["total"] == 3
    assert body["pages"] == 2
    assert len(body["items"]) == 1


def test_admin_lists_loans_at_any_campus(loans_setup):
    client, *_ = loans_setup

    response = client.get(
        "/api/campus/loans",
        headers=auth_headers(client, "admin"),
    )

    assert response.status_code == 200
    assert response.json()["total"] == 3


def test_student_cannot_list_all_loans(loans_setup):
    client, _, alice, _ = loans_setup

    response = client.get(
        "/api/campus/loans",
        headers=auth_headers(client, "student", user_id=alice),
    )

    assert response.status_code == 403


def test_librarian_of_other_campus_cannot_list_loans(loans_setup):
    client, *_ = loans_setup

    response = client.get(
        "/api/campus/loans",
        headers=auth_headers(client, "librarian", campus="B"),
    )

    assert response.status_code == 403
