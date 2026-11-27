from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from backend.catalogue.main import create_catalogue_app
from backend.catalogue.models import CatalogueBase
from library_backend.config import Settings
from library_backend.security.tokens import create_access_token


@pytest.fixture
def catalogue_client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    CatalogueBase.metadata.create_all(bind=engine)

    settings = Settings(
        service_name="catalogue-api-test",
        jwt_secret_key=SecretStr(
            "test-signing-secret-key-with-at-least-32-bytes"
        ),
        jwt_algorithm="HS256",
        access_token_expire_minutes=30,
    )

    app = create_catalogue_app(settings=settings, engine=engine)
    client = TestClient(app)

    try:
        yield client
    finally:
        client.close()
        engine.dispose()


def authorization_headers(client: TestClient, role: str) -> dict[str, str]:
    token = create_access_token(
        subject=str(uuid4()),
        role=role,
        settings=client.app.state.settings,
    )

    return {"Authorization": f"Bearer {token}"}


def create_book_payload(
    isbn="9780306406157",
    title="Distributed Systems",
):
    return {
        "isbn": isbn,
        "title": title,
        "subtitle": "Principles and Paradigms",
        "authors": ["Andrew Tanenbaum", "Maarten van Steen"],
        "publisher": "Example Publishing",
        "publication_year": 2017,
        "language": "en",
        "description": "An introduction to distributed systems.",
        "subjects": ["Computer Science", "Distributed Systems"],
    }


def create_book(
    client: TestClient,
    isbn="9780306406157",
    title="Distributed Systems",
):
    return client.post(
        "/api/catalogue/books",
        json=create_book_payload(isbn=isbn, title=title),
        headers=authorization_headers(client, "librarian"),
    )


def test_catalogue_health_is_public(catalogue_client):
    response = catalogue_client.get("/api/catalogue/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "service": "catalogue-api",
    }


def test_list_books_requires_authentication(catalogue_client):
    response = catalogue_client.get("/api/catalogue/books")

    assert response.status_code == 401


def test_list_books_rejects_invalid_token(catalogue_client):
    response = catalogue_client.get(
        "/api/catalogue/books",
        headers={"Authorization": "Bearer invalid.token.value"},
    )

    assert response.status_code == 401


def test_student_can_read_catalogue(catalogue_client):
    create_book(catalogue_client)

    response = catalogue_client.get(
        "/api/catalogue/books",
        headers=authorization_headers(catalogue_client, "student"),
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1


def test_student_cannot_create_book(catalogue_client):
    response = catalogue_client.post(
        "/api/catalogue/books",
        json=create_book_payload(),
        headers=authorization_headers(catalogue_client, "student"),
    )

    assert response.status_code == 403


def test_librarian_can_create_book(catalogue_client):
    response = create_book(catalogue_client)

    assert response.status_code == 201

    body = response.json()

    assert body["title"] == "Distributed Systems"
    assert body["isbn"] == "9780306406157"
    assert body["authors"] == [
        "Andrew Tanenbaum",
        "Maarten van Steen",
    ]
    assert "id" in body
    assert "created_at" in body
    assert "updated_at" in body


def test_admin_can_create_book(catalogue_client):
    response = catalogue_client.post(
        "/api/catalogue/books",
        json=create_book_payload(),
        headers=authorization_headers(catalogue_client, "admin"),
    )

    assert response.status_code == 201


def test_create_book_normalizes_fields(catalogue_client):
    payload = create_book_payload()
    payload["isbn"] = "978-0-306-40615-7"
    payload["title"] = "  Distributed Systems  "
    payload["authors"] = [" Andrew Tanenbaum "]

    response = catalogue_client.post(
        "/api/catalogue/books",
        json=payload,
        headers=authorization_headers(catalogue_client, "librarian"),
    )

    assert response.status_code == 201
    assert response.json()["isbn"] == "9780306406157"
    assert response.json()["title"] == "Distributed Systems"
    assert response.json()["authors"] == ["Andrew Tanenbaum"]


def test_create_book_rejects_duplicate_isbn(catalogue_client):
    first = create_book(catalogue_client)
    second = create_book(catalogue_client, title="Another Book")

    assert first.status_code == 201
    assert second.status_code == 409


def test_create_book_rejects_invalid_isbn(catalogue_client):
    payload = create_book_payload(isbn="invalid")

    response = catalogue_client.post(
        "/api/catalogue/books",
        json=payload,
        headers=authorization_headers(catalogue_client, "librarian"),
    )

    assert response.status_code == 422


def test_create_book_rejects_unknown_fields(catalogue_client):
    payload = create_book_payload()
    payload["campus"] = "A"

    response = catalogue_client.post(
        "/api/catalogue/books",
        json=payload,
        headers=authorization_headers(catalogue_client, "librarian"),
    )

    assert response.status_code == 422


def test_get_book_by_id(catalogue_client):
    created = create_book(catalogue_client)
    book_id = created.json()["id"]

    response = catalogue_client.get(
        f"/api/catalogue/books/{book_id}",
        headers=authorization_headers(catalogue_client, "student"),
    )

    assert response.status_code == 200
    assert response.json()["id"] == book_id


def test_get_missing_book_returns_404(catalogue_client):
    response = catalogue_client.get(
        f"/api/catalogue/books/{uuid4()}",
        headers=authorization_headers(catalogue_client, "student"),
    )

    assert response.status_code == 404


def test_update_book(catalogue_client):
    created = create_book(catalogue_client)
    book_id = created.json()["id"]

    response = catalogue_client.patch(
        f"/api/catalogue/books/{book_id}",
        json={"title": "Updated Distributed Systems"},
        headers=authorization_headers(catalogue_client, "librarian"),
    )

    assert response.status_code == 200
    assert response.json()["title"] == "Updated Distributed Systems"
    assert response.json()["isbn"] == "9780306406157"


def test_update_book_rejects_empty_payload(catalogue_client):
    created = create_book(catalogue_client)
    book_id = created.json()["id"]

    response = catalogue_client.patch(
        f"/api/catalogue/books/{book_id}",
        json={},
        headers=authorization_headers(catalogue_client, "librarian"),
    )

    assert response.status_code == 422


def test_update_book_rejects_duplicate_isbn(catalogue_client):
    first = create_book(catalogue_client)
    second = create_book(
        catalogue_client,
        isbn="9780131103627",
        title="C Programming Language",
    )

    response = catalogue_client.patch(
        f"/api/catalogue/books/{second.json()['id']}",
        json={"isbn": first.json()["isbn"]},
        headers=authorization_headers(catalogue_client, "librarian"),
    )

    assert response.status_code == 409


def test_delete_book(catalogue_client):
    created = create_book(catalogue_client)
    book_id = created.json()["id"]

    response = catalogue_client.delete(
        f"/api/catalogue/books/{book_id}",
        headers=authorization_headers(catalogue_client, "librarian"),
    )

    assert response.status_code == 204

    lookup = catalogue_client.get(
        f"/api/catalogue/books/{book_id}",
        headers=authorization_headers(catalogue_client, "student"),
    )

    assert lookup.status_code == 404


def test_student_cannot_delete_book(catalogue_client):
    created = create_book(catalogue_client)

    response = catalogue_client.delete(
        f"/api/catalogue/books/{created.json()['id']}",
        headers=authorization_headers(catalogue_client, "student"),
    )

    assert response.status_code == 403


def test_search_by_query(catalogue_client):
    create_book(catalogue_client)

    create_book(
        catalogue_client,
        isbn="9780131103627",
        title="The C Programming Language",
    )

    response = catalogue_client.get(
        "/api/catalogue/books",
        params={"q": "C Programming Language"},
        headers=authorization_headers(catalogue_client, "student"),
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["title"] == "The C Programming Language"


def test_search_by_author(catalogue_client):
    create_book(catalogue_client)

    response = catalogue_client.get(
        "/api/catalogue/books",
        params={"author": "tanenbaum"},
        headers=authorization_headers(catalogue_client, "student"),
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1


def test_search_by_subject(catalogue_client):
    create_book(catalogue_client)

    response = catalogue_client.get(
        "/api/catalogue/books",
        params={"subject": "computer science"},
        headers=authorization_headers(catalogue_client, "student"),
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1


def test_search_by_isbn(catalogue_client):
    create_book(catalogue_client)

    response = catalogue_client.get(
        "/api/catalogue/books",
        params={"isbn": "978-0-306-40615-7"},
        headers=authorization_headers(catalogue_client, "student"),
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1


def test_search_filters_can_be_combined(catalogue_client):
    create_book(catalogue_client)

    create_book(
        catalogue_client,
        isbn="9780131103627",
        title="The C Programming Language",
    )

    response = catalogue_client.get(
        "/api/catalogue/books",
        params={
            "language": "en",
            "publisher": "Example",
            "title": "Distributed",
        },
        headers=authorization_headers(catalogue_client, "student"),
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1


def test_list_books_paginates_results(catalogue_client):
    create_book(catalogue_client, "9780306406157", "Book A")
    create_book(catalogue_client, "9780131103627", "Book B")
    create_book(catalogue_client, "9781492056355", "Book C")

    headers = authorization_headers(catalogue_client, "student")

    first_page = catalogue_client.get(
        "/api/catalogue/books",
        params={"page": 1, "page_size": 2},
        headers=headers,
    )

    second_page = catalogue_client.get(
        "/api/catalogue/books",
        params={"page": 2, "page_size": 2},
        headers=headers,
    )

    assert first_page.status_code == 200
    assert first_page.json()["total"] == 3
    assert first_page.json()["pages"] == 2
    assert len(first_page.json()["items"]) == 2

    assert second_page.status_code == 200
    assert len(second_page.json()["items"]) == 1


def test_list_books_rejects_excessive_page_size(catalogue_client):
    response = catalogue_client.get(
        "/api/catalogue/books",
        params={"page_size": 101},
        headers=authorization_headers(catalogue_client, "student"),
    )

    assert response.status_code == 422
