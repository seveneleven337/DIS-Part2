"""The catalogue's books table is range-partitioned by book id (Part 1, 3.3)."""

import uuid

from conftest import api_request, connect_database
from test_catalogue_api import create_test_token, wait_for_catalogue_replica


PARTITIONS = ["books_p1", "books_p2", "books_p3", "books_p4"]


def isbn13():
    """A random 13-digit ISBN-shaped string (the API doesn't check the checksum)."""
    return "978" + str(uuid.uuid4().int)[:10]


def create_book(token, title, isbn=None):
    payload = {"title": title}

    if isbn:
        payload["isbn"] = isbn

    return api_request("/api/catalogue/books", method="POST", payload=payload, token=token)


def test_books_is_partitioned_into_four_ranges():
    with connect_database("CATALOGUE", "catalogue-db-primary") as connection:
        strategy = connection.execute(
            "SELECT partstrat FROM pg_partitioned_table "
            "WHERE partrelid = 'books'::regclass"
        ).fetchone()
        partitions = connection.execute(
            "SELECT inhrelid::regclass::text FROM pg_inherits "
            "WHERE inhparent = 'books'::regclass ORDER BY 1"
        ).fetchall()

    assert strategy == ("r",)
    assert [row[0] for row in partitions] == PARTITIONS


def test_books_spread_over_the_partitions():
    token = create_test_token("librarian")
    created = [create_book(token, f"Spread {n}") for n in range(40)]
    assert all(status == 201 for status, _ in created)
    ids = [book["id"] for _, book in created]

    with connect_database("CATALOGUE", "catalogue-db-primary") as connection:
        rows = connection.execute(
            "SELECT tableoid::regclass::text, count(*) FROM books "
            "WHERE id = ANY(%s::uuid[]) GROUP BY 1",
            (ids,),
        ).fetchall()

    used = {name for name, _count in rows}

    # 40 random ids landing in fewer than 3 of 4 ranges is very unlikely.
    assert len(used) >= 3
    assert used <= set(PARTITIONS)
    assert sum(count for _name, count in rows) == 40


def test_lookup_by_id_only_reads_one_partition():
    token = create_test_token("librarian")
    _, book = create_book(token, "Pruning check")

    with connect_database("CATALOGUE", "catalogue-db-primary") as connection:
        plan = "\n".join(
            row[0]
            for row in connection.execute(
                "EXPLAIN SELECT * FROM books WHERE id = %s", (book["id"],)
            ).fetchall()
        )

    assert sum(name in plan for name in PARTITIONS) == 1, plan


def test_isbn_stays_unique_across_partitions():
    token = create_test_token("librarian")
    isbn = isbn13()

    first_status, first = create_book(token, "First", isbn)
    assert first_status == 201

    # Ids are random, so most of the time the two books sit in different
    # partitions; uniqueness comes from book_isbns either way.
    second_status, _ = create_book(token, "Second", isbn)

    assert second_status == 409


def test_changing_or_deleting_a_book_frees_its_isbn():
    token = create_test_token("librarian")
    admin = create_test_token("admin")
    old_isbn, new_isbn = isbn13(), isbn13()

    _, book = create_book(token, "Renumbered", old_isbn)
    status, _ = api_request(
        f"/api/catalogue/books/{book['id']}",
        method="PATCH",
        payload={"isbn": new_isbn},
        token=token,
    )
    assert status == 200

    status, reuse = create_book(token, "Takes the old ISBN", old_isbn)
    assert status == 201

    status, _ = api_request(f"/api/catalogue/books/{reuse['id']}", method="DELETE", token=admin)
    assert status in (200, 204)

    status, _ = create_book(token, "Takes it again", old_isbn)
    assert status == 201


def test_replicas_have_the_same_partitions():
    token = create_test_token("librarian")
    title = f"Replicated partition {uuid.uuid4().hex}"
    _, book = create_book(token, title)

    for host in ("catalogue-db-replica-a", "catalogue-db-replica-b", "catalogue-db-replica-c"):
        wait_for_catalogue_replica(host, book["id"], title)

        with connect_database("CATALOGUE", host) as connection:
            count = connection.execute(
                "SELECT count(*) FROM pg_inherits WHERE inhparent = 'books'::regclass"
            ).fetchone()[0]

        assert count == 4
