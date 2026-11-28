from uuid import uuid4

import pytest

from backend.campus.models import CopyStatus
from campus_helpers import auth_headers, insert_copy


def test_list_copies_requires_authentication(campus_client):
    response = campus_client.get("/api/campus/copies")

    assert response.status_code == 401


def test_list_copies_rejects_unknown_role(campus_client):
    response = campus_client.get(
        "/api/campus/copies",
        headers=auth_headers(campus_client, "visitor"),
    )

    assert response.status_code == 403


@pytest.mark.parametrize("role", ["student", "librarian", "admin"])
def test_list_copies_allowed_for_inventory_readers(campus_client, role):
    insert_copy(campus_client, barcode="A-000001")

    response = campus_client.get(
        "/api/campus/copies",
        headers=auth_headers(campus_client, role, campus="A"),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["barcode"] == "A-000001"
    assert body["items"][0]["status"] == "AVAILABLE"


def test_list_copies_filters_by_catalogue_book_and_status(campus_client):
    book_id = uuid4()
    other_book_id = uuid4()

    insert_copy(campus_client, "A-000001", book_id, CopyStatus.AVAILABLE)
    insert_copy(campus_client, "A-000002", book_id, CopyStatus.LOANED)
    insert_copy(campus_client, "A-000003", other_book_id, CopyStatus.AVAILABLE)

    headers = auth_headers(campus_client, "student")

    by_book = campus_client.get(
        "/api/campus/copies",
        params={"catalogue_book_id": str(book_id)},
        headers=headers,
    ).json()

    assert by_book["total"] == 2
    assert {item["barcode"] for item in by_book["items"]} == {
        "A-000001",
        "A-000002",
    }

    by_book_and_status = campus_client.get(
        "/api/campus/copies",
        params={"catalogue_book_id": str(book_id), "status": "AVAILABLE"},
        headers=headers,
    ).json()

    assert by_book_and_status["total"] == 1
    assert by_book_and_status["items"][0]["barcode"] == "A-000001"

    by_status = campus_client.get(
        "/api/campus/copies",
        params={"status": "AVAILABLE"},
        headers=headers,
    ).json()

    assert by_status["total"] == 2


def test_list_copies_rejects_invalid_status(campus_client):
    response = campus_client.get(
        "/api/campus/copies",
        params={"status": "BROKEN"},
        headers=auth_headers(campus_client, "student"),
    )

    assert response.status_code == 422


def test_list_copies_is_paginated(campus_client):
    for number in range(1, 6):
        insert_copy(campus_client, barcode=f"A-{number:06d}")

    response = campus_client.get(
        "/api/campus/copies",
        params={"page": 2, "page_size": 2},
        headers=auth_headers(campus_client, "student"),
    )

    assert response.status_code == 200
    body = response.json()

    assert body["total"] == 5
    assert body["page"] == 2
    assert body["page_size"] == 2
    assert body["pages"] == 3
    assert [item["barcode"] for item in body["items"]] == [
        "A-000003",
        "A-000004",
    ]


def test_list_copies_empty(campus_client):
    response = campus_client.get(
        "/api/campus/copies",
        headers=auth_headers(campus_client, "student"),
    )

    assert response.json() == {
        "items": [],
        "total": 0,
        "page": 1,
        "page_size": 20,
        "pages": 0,
    }


@pytest.mark.parametrize("page_size", [0, 101])
def test_list_copies_rejects_invalid_page_size(campus_client, page_size):
    response = campus_client.get(
        "/api/campus/copies",
        params={"page_size": page_size},
        headers=auth_headers(campus_client, "student"),
    )

    assert response.status_code == 422


def test_get_copy_by_id(campus_client):
    physical_copy = insert_copy(campus_client, barcode="A-000042")

    response = campus_client.get(
        f"/api/campus/copies/{physical_copy.id}",
        headers=auth_headers(campus_client, "student"),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == str(physical_copy.id)
    assert body["barcode"] == "A-000042"
    assert body["catalogue_book_id"] == str(physical_copy.catalogue_book_id)
    assert body["shelf_location"] == "SHELF-1"


def test_get_copy_returns_404_for_unknown_id(campus_client):
    response = campus_client.get(
        f"/api/campus/copies/{uuid4()}",
        headers=auth_headers(campus_client, "student"),
    )

    assert response.status_code == 404


def test_get_copy_requires_authentication(campus_client):
    response = campus_client.get(f"/api/campus/copies/{uuid4()}")

    assert response.status_code == 401
