import pytest

from conftest import api_request, connect_database


CAMPUSES = [
    ("a", "A", "campus-a-api", "CAMPUS_A"),
    ("b", "B", "campus-b-api", "CAMPUS_B"),
    ("c", "C", "campus-c-api", "CAMPUS_C"),
]


@pytest.mark.parametrize(
    ("slug", "campus_id", "service_name", "database_prefix"),
    CAMPUSES,
)
def test_campus_api_identity(slug, campus_id, service_name, database_prefix):
    status, payload = api_request(f"/api/campuses/{slug}/info")

    assert status == 200
    assert payload == {
        "campus_id": campus_id,
        "service": service_name,
    }


@pytest.mark.parametrize(
    ("slug", "campus_id", "service_name", "database_prefix"),
    CAMPUSES,
)
def test_campus_database_has_physical_copies_table(
    slug,
    campus_id,
    service_name,
    database_prefix,
):
    with connect_database(database_prefix, f"campus-{slug}-db") as connection:
        result = connection.execute(
            """
            SELECT EXISTS (
                SELECT 1
                FROM information_schema.tables
                WHERE table_schema = 'public'
                  AND table_name = 'physical_copies'
            )
            """
        ).fetchone()

    assert result is not None
    assert result[0] is True


@pytest.mark.parametrize(
    ("slug", "campus_id", "service_name", "database_prefix"),
    CAMPUSES,
)
def test_campus_api_role_has_limited_privileges(
    slug,
    campus_id,
    service_name,
    database_prefix,
):
    role_name = f"campus_{campus_id.lower()}_api"

    with connect_database(database_prefix, f"campus-{slug}-db") as connection:
        result = connection.execute(
            """
            SELECT
                rolcanlogin,
                rolsuper,
                rolcreatedb,
                rolcreaterole
            FROM pg_roles
            WHERE rolname = %s
            """,
            (role_name,),
        ).fetchone()

    assert result is not None
    assert result == (True, False, False, False)


@pytest.mark.parametrize(
    ("slug", "campus_id", "service_name", "database_prefix"),
    CAMPUSES,
)
def test_campus_database_allows_prepared_transactions(
    slug,
    campus_id,
    service_name,
    database_prefix,
):
    with connect_database(database_prefix, f"campus-{slug}-db") as connection:
        value = connection.execute("SHOW max_prepared_transactions").fetchone()[0]

    assert int(value) > 0
