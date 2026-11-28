from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.catalogue.config import CatalogueSettings
from backend.catalogue.main import create_catalogue_app
from backend.catalogue.models import Book, CatalogueBase
from backend.catalogue.read_replicas import SOURCE_HEADER, replica_name
from library_backend.config import Settings
from library_backend.security.tokens import create_access_token


SETTINGS = Settings(
    service_name="catalogue-api-test",
    jwt_secret_key=SecretStr("test-signing-secret-key-with-at-least-32-bytes"),
    jwt_algorithm="HS256",
)


def memory_engine():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    CatalogueBase.metadata.create_all(bind=engine)

    return engine


def file_engine(path):
    engine = create_engine(
        f"sqlite:///{path}",
        connect_args={"check_same_thread": False},
    )
    CatalogueBase.metadata.create_all(bind=engine)

    return engine


def unreachable_engine(tmp_path):
    return create_engine(f"sqlite:///{tmp_path / 'missing' / 'replica.db'}")


def headers(role):
    token = create_access_token(subject=str(uuid4()), role=role, settings=SETTINGS)

    return {"Authorization": f"Bearer {token}"}


def add_book(engine, title):
    with Session(engine) as session:
        book = Book(title=title, authors=[], subjects=[], language="en")
        session.add(book)
        session.commit()

        return book.id


@pytest.fixture
def make_client():
    clients = []

    def factory(primary, read_engines=None):
        app = create_catalogue_app(
            settings=SETTINGS,
            engine=primary,
            read_engines=read_engines or [],
        )
        client = TestClient(app)
        clients.append(client)

        return client

    yield factory

    for client in clients:
        client.close()


def test_reads_use_primary_without_replicas(make_client):
    primary = memory_engine()
    book_id = add_book(primary, "Primary only")
    client = make_client(primary)

    response = client.get(f"/api/catalogue/books/{book_id}", headers=headers("student"))

    assert response.status_code == 200
    assert response.headers[SOURCE_HEADER] == "primary"


def test_reads_go_to_replica_and_writes_to_primary(make_client, tmp_path):
    primary = memory_engine()
    replica = file_engine(tmp_path / "replica.db")
    replica_book = add_book(replica, "Replicated book")
    client = make_client(primary, [replica])

    read = client.get(f"/api/catalogue/books/{replica_book}", headers=headers("student"))

    assert read.status_code == 200
    assert read.headers[SOURCE_HEADER] == replica_name(replica)

    created = client.post(
        "/api/catalogue/books",
        json={"title": "New book"},
        headers=headers("librarian"),
    )

    assert created.status_code == 201

    with Session(primary) as session:
        assert session.get(Book, UUID(created.json()["id"])) is not None

    with Session(replica) as session:
        assert session.query(Book).filter_by(title="New book").count() == 0


def test_reads_rotate_over_replicas(make_client, tmp_path):
    primary = memory_engine()
    replicas = [file_engine(tmp_path / f"replica-{n}.db") for n in range(2)]
    client = make_client(primary, replicas)

    sources = [
        client.get("/api/catalogue/books", headers=headers("student")).headers[SOURCE_HEADER]
        for _ in range(4)
    ]

    names = [replica_name(engine) for engine in replicas]

    assert sources == names + names


def test_unreachable_replica_is_skipped(make_client, tmp_path):
    primary = memory_engine()
    healthy = file_engine(tmp_path / "healthy.db")
    client = make_client(primary, [unreachable_engine(tmp_path), healthy])

    sources = {
        client.get("/api/catalogue/books", headers=headers("student")).headers[SOURCE_HEADER]
        for _ in range(3)
    }

    assert sources == {replica_name(healthy)}


def test_falls_back_to_primary_when_no_replica_answers(make_client, tmp_path):
    primary = memory_engine()
    book_id = add_book(primary, "Still readable")
    client = make_client(primary, [unreachable_engine(tmp_path)])

    response = client.get(f"/api/catalogue/books/{book_id}", headers=headers("student"))

    assert response.status_code == 200
    assert response.headers[SOURCE_HEADER] == "primary"


def test_settings_parse_replica_urls():
    settings = CatalogueSettings(
        catalogue_read_database_urls=SecretStr(
            "postgresql://r@replica-a/db, postgresql://r@replica-b/db,"
        )
    )

    assert settings.read_database_urls == [
        "postgresql://r@replica-a/db",
        "postgresql://r@replica-b/db",
    ]
