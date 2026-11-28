from uuid import uuid4

import pytest

from backend.campus.barcodes import owning_campus_of
from backend.campus.models import CopyStatus
from campus_helpers import auth_headers, insert_copy


def create_copy(client, headers, **overrides):
    payload = {"catalogue_book_id": str(uuid4()), **overrides}

    return client.post("/api/campus/copies", json=payload, headers=headers)


@pytest.mark.parametrize("campus_id", ["A", "B", "C"])
def test_home_librarian_can_create_copy_with_generated_barcode(
    campus_client_factory,
    campus_id,
):
    client = campus_client_factory(campus_id)
    headers = auth_headers(client, "librarian", campus=campus_id)
    book_id = uuid4()

    first = create_copy(
        client,
        headers,
        catalogue_book_id=str(book_id),
        shelf_location="  QA76 ",
        acquired_at="2025-02-01",
    )
    second = create_copy(client, headers)

    assert first.status_code == 201
    body = first.json()
    assert body["barcode"] == f"{campus_id}-000001"
    assert body["catalogue_book_id"] == str(book_id)
    assert body["status"] == "AVAILABLE"
    assert body["shelf_location"] == "QA76"
    assert body["acquired_at"] == "2025-02-01"

    assert second.status_code == 201
    assert second.json()["barcode"] == f"{campus_id}-000002"


def test_admin_can_create_copy_at_any_campus(campus_client_factory):
    client = campus_client_factory("C")

    response = create_copy(client, auth_headers(client, "admin"))

    assert response.status_code == 201
    assert response.json()["barcode"] == "C-000001"


def test_librarian_of_other_campus_cannot_create_copy(campus_client):
    response = create_copy(
        campus_client,
        auth_headers(campus_client, "librarian", campus="B"),
    )

    assert response.status_code == 403


def test_librarian_without_campus_claim_cannot_create_copy(campus_client):
    response = create_copy(
        campus_client,
        auth_headers(campus_client, "librarian"),
    )

    assert response.status_code == 403


def test_student_cannot_create_copy(campus_client):
    response = create_copy(
        campus_client,
        auth_headers(campus_client, "student", campus="A"),
    )

    assert response.status_code == 403


def test_create_copy_requires_authentication(campus_client):
    response = campus_client.post(
        "/api/campus/copies",
        json={"catalogue_book_id": str(uuid4())},
    )

    assert response.status_code == 401


def test_create_copy_accepts_explicit_barcode_and_continues_sequence(
    campus_client,
):
    headers = auth_headers(campus_client, "librarian", campus="A")

    explicit = create_copy(campus_client, headers, barcode=" a-000123 ")
    generated = create_copy(campus_client, headers)

    assert explicit.status_code == 201
    assert explicit.json()["barcode"] == "A-000123"
    assert generated.json()["barcode"] == "A-000124"


def test_create_copy_rejects_barcode_of_other_campus(campus_client):
    response = create_copy(
        campus_client,
        auth_headers(campus_client, "librarian", campus="A"),
        barcode="B-000001",
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "barcode",
    ["000001", "A000001", "A-12", "A-ABCDEF", "", "D-000001"],
)
def test_create_copy_rejects_malformed_barcode(campus_client, barcode):
    response = create_copy(
        campus_client,
        auth_headers(campus_client, "librarian", campus="A"),
        barcode=barcode,
    )

    assert response.status_code == 422


def test_create_copy_rejects_duplicate_barcode(campus_client):
    headers = auth_headers(campus_client, "librarian", campus="A")

    first = create_copy(campus_client, headers, barcode="A-000500")
    second = create_copy(campus_client, headers, barcode="A-000500")

    assert first.status_code == 201
    assert second.status_code == 409


def test_create_copy_rejects_client_supplied_status(campus_client):
    response = create_copy(
        campus_client,
        auth_headers(campus_client, "librarian", campus="A"),
        status="LOANED",
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    ("barcode", "expected"),
    [
        ("A-000123", "A"),
        ("b-000001", "B"),
        ("C-123456789012", "C"),
        ("D-000001", None),
        ("A-1", None),
        ("CAMPUS-A-000001", None),
    ],
)
def test_owning_campus_is_derived_from_barcode(barcode, expected):
    assert owning_campus_of(barcode) == expected


def test_update_copy_status_and_shelf_location(campus_client):
    physical_copy = insert_copy(campus_client, barcode="A-000001")

    response = campus_client.patch(
        f"/api/campus/copies/{physical_copy.id}",
        json={"status": "MAINTENANCE", "shelf_location": "REPAIR-DESK"},
        headers=auth_headers(campus_client, "librarian", campus="A"),
    )

    assert response.status_code == 200
    assert response.json()["status"] == "MAINTENANCE"
    assert response.json()["shelf_location"] == "REPAIR-DESK"


def test_update_copy_shelf_location_only_keeps_status(campus_client):
    physical_copy = insert_copy(
        campus_client,
        barcode="A-000001",
        status=CopyStatus.LOANED,
    )

    response = campus_client.patch(
        f"/api/campus/copies/{physical_copy.id}",
        json={"shelf_location": "B-02"},
        headers=auth_headers(campus_client, "admin"),
    )

    assert response.status_code == 200
    assert response.json()["status"] == "LOANED"
    assert response.json()["shelf_location"] == "B-02"


def test_update_copy_cannot_set_loaned(campus_client):
    physical_copy = insert_copy(campus_client, barcode="A-000001")

    response = campus_client.patch(
        f"/api/campus/copies/{physical_copy.id}",
        json={"status": "LOANED"},
        headers=auth_headers(campus_client, "librarian", campus="A"),
    )

    assert response.status_code == 422


def test_update_copy_cannot_change_status_of_loaned_copy(campus_client):
    physical_copy = insert_copy(
        campus_client,
        barcode="A-000001",
        status=CopyStatus.LOANED,
    )

    response = campus_client.patch(
        f"/api/campus/copies/{physical_copy.id}",
        json={"status": "AVAILABLE"},
        headers=auth_headers(campus_client, "librarian", campus="A"),
    )

    assert response.status_code == 409


def test_update_copy_requires_a_field(campus_client):
    physical_copy = insert_copy(campus_client, barcode="A-000001")

    response = campus_client.patch(
        f"/api/campus/copies/{physical_copy.id}",
        json={},
        headers=auth_headers(campus_client, "librarian", campus="A"),
    )

    assert response.status_code == 422


def test_update_copy_returns_404_for_unknown_copy(campus_client):
    response = campus_client.patch(
        f"/api/campus/copies/{uuid4()}",
        json={"status": "MAINTENANCE"},
        headers=auth_headers(campus_client, "librarian", campus="A"),
    )

    assert response.status_code == 404


def test_librarian_of_other_campus_cannot_update_copy(campus_client):
    physical_copy = insert_copy(campus_client, barcode="A-000001")

    response = campus_client.patch(
        f"/api/campus/copies/{physical_copy.id}",
        json={"status": "MAINTENANCE"},
        headers=auth_headers(campus_client, "librarian", campus="C"),
    )

    assert response.status_code == 403


def test_in_transit_copy_can_be_received_back_to_available(campus_client):
    physical_copy = insert_copy(
        campus_client,
        barcode="A-000001",
        status=CopyStatus.IN_TRANSIT,
    )

    response = campus_client.patch(
        f"/api/campus/copies/{physical_copy.id}",
        json={"status": "AVAILABLE"},
        headers=auth_headers(campus_client, "librarian", campus="A"),
    )

    assert response.status_code == 200
    assert response.json()["status"] == "AVAILABLE"


def test_copies_can_be_filtered_by_in_transit(campus_client):
    insert_copy(campus_client, barcode="A-000001", status=CopyStatus.IN_TRANSIT)
    insert_copy(campus_client, barcode="A-000002")

    response = campus_client.get(
        "/api/campus/copies",
        params={"status": "IN_TRANSIT"},
        headers=auth_headers(campus_client, "student"),
    )

    assert response.json()["total"] == 1
    assert response.json()["items"][0]["barcode"] == "A-000001"
