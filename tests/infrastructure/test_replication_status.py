
from conftest import connect_database


def test_users_replication_is_synchronous():
    with connect_database("USERS", "users-db-primary") as connection:
        rows = connection.execute(
            """
            SELECT application_name, state, sync_state
            FROM pg_stat_replication
            """
        ).fetchall()

    assert len(rows) == 1
    assert rows[0][0] == "users_standby"
    assert rows[0][1] == "streaming"
    assert rows[0][2] == "sync"


def test_catalogue_replicas_are_asynchronous():
    with connect_database("CATALOGUE", "catalogue-db-primary") as connection:
        rows = connection.execute(
            """
            SELECT application_name, state, sync_state
            FROM pg_stat_replication
            ORDER BY application_name
            """
        ).fetchall()

    expected = {
        "catalogue_replica_a",
        "catalogue_replica_b",
        "catalogue_replica_c",
    }

    actual = {row[0] for row in rows}

    assert actual == expected

    for application_name, state, sync_state in rows:
        assert state == "streaming", application_name
        assert sync_state == "async", application_name
