import os
import time
import uuid
from datetime import datetime, timedelta, timezone

import jwt

from conftest import api_request, connect_database


def create_test_token(role):
    secret = os.environ["JWT_SECRET_KEY"]
    now = datetime.now(timezone.utc)

    payload = {
        "sub": str(uuid.uuid4()),
        "role": role,
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=5),
    }

    return jwt.encode(
        payload,
        secret,
        algorithm="HS256",
    )


def wait_for_catalogue_replica(
    host,
    book_id,
    expected_title,
    timeout=45,
):
    deadline = time.monotonic() + timeout
    last_error = None

    while time.monotonic() < deadline:
        try:
            with connect_database(
                "CATALOGUE",
                host,
            ) as connection:
                result = connection.execute(
                    """
                    SELECT title
                    FROM books
                    WHERE id = %s
                    """,
                    (book_id,),
                ).fetchone()

                if result and result[0] == expected_title:
                    return

        except Exception as error:
            last_error = error

        time.sleep(1)

    raise AssertionError(
        f"Catalogue replication timeout for {host}. "
        f"Last error: {last_error}"
    )


def test_catalogue_api_requires_authentication():
    status, _ = api_request("/api/catalogue/books")

    assert status == 401


def test_catalogue_api_student_can_read_but_cannot_manage():
    student_token = create_test_token("student")

    read_status, _ = api_request(
        "/api/catalogue/books",
        token=student_token,
    )

    create_status, _ = api_request(
        "/api/catalogue/books",
        method="POST",
        payload={
            "title": "Forbidden integration test book",
            "authors": ["Integration Test"],
            "language": "en",
            "subjects": ["testing"],
        },
        token=student_token,
    )

    assert read_status == 200
    assert create_status == 403


def test_catalogue_api_crud_and_replication():
    admin_token = create_test_token("admin")

    isbn = str(uuid.uuid4().int % (10 ** 13)).zfill(13)

    original_title = f"Catalogue Integration {uuid.uuid4().hex}"
    updated_title = f"{original_title} Updated"

    payload = {
        "isbn": isbn,
        "title": original_title,
        "authors": ["Integration Test Author"],
        "publisher": "DIS Integration Tests",
        "publication_year": 2026,
        "language": "en",
        "description": "Catalogue API integration test record.",
        "subjects": ["distributed systems", "testing"],
    }

    create_status, created_book = api_request(
        "/api/catalogue/books",
        method="POST",
        payload=payload,
        token=admin_token,
    )

    assert create_status == 201
    assert created_book["title"] == original_title
    assert created_book["isbn"] == isbn

    book_id = created_book["id"]

    get_status, retrieved_book = api_request(
        f"/api/catalogue/books/{book_id}",
        token=admin_token,
    )

    assert get_status == 200
    assert retrieved_book["id"] == book_id

    update_status, updated_book = api_request(
        f"/api/catalogue/books/{book_id}",
        method="PATCH",
        payload={
            "title": updated_title,
        },
        token=admin_token,
    )

    assert update_status == 200
    assert updated_book["title"] == updated_title

    with connect_database(
        "CATALOGUE",
        "catalogue-db-primary",
    ) as connection:
        persisted_book = connection.execute(
            """
            SELECT title, isbn
            FROM books
            WHERE id = %s
            """,
            (book_id,),
        ).fetchone()

    assert persisted_book is not None
    assert persisted_book[0] == updated_title
    assert persisted_book[1] == isbn

    for replica_host in (
        "catalogue-db-replica-a",
        "catalogue-db-replica-b",
        "catalogue-db-replica-c",
    ):
        wait_for_catalogue_replica(
            replica_host,
            book_id,
            updated_title,
        )

    delete_status, _ = api_request(
        f"/api/catalogue/books/{book_id}",
        method="DELETE",
        token=admin_token,
    )

    assert delete_status == 204

    with connect_database(
        "CATALOGUE",
        "catalogue-db-primary",
    ) as connection:
        deleted_book = connection.execute(
            """
            SELECT id
            FROM books
            WHERE id = %s
            """,
            (book_id,),
        ).fetchone()

    assert deleted_book is None


def catalogue_read_source(path, token):
    from urllib.request import Request, urlopen

    from conftest import gateway_url

    request = Request(
        gateway_url(path),
        headers={"Authorization": f"Bearer {token}"},
    )

    with urlopen(request, timeout=10) as response:
        return response.status, response.headers["X-Catalogue-Source"]


def test_catalogue_reads_are_spread_over_the_replicas():
    librarian_token = create_test_token("librarian")
    student_token = create_test_token("student")
    title = f"Read routing {uuid.uuid4().hex}"

    status, book = api_request(
        "/api/catalogue/books",
        method="POST",
        payload={"title": title},
        token=librarian_token,
    )
    assert status == 201

    for host in (
        "catalogue-db-replica-a",
        "catalogue-db-replica-b",
        "catalogue-db-replica-c",
    ):
        wait_for_catalogue_replica(host, book["id"], title)

    sources = set()

    for _ in range(6):
        status, source = catalogue_read_source(
            f"/api/catalogue/books/{book['id']}",
            student_token,
        )
        assert status == 200
        sources.add(source)

    assert sources == {
        "catalogue-db-replica-a",
        "catalogue-db-replica-b",
        "catalogue-db-replica-c",
    }
