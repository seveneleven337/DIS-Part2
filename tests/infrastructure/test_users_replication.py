
import uuid

from conftest import connect_database, wait_for_replica


def test_users_primary_replicates_to_standby():
    test_id = uuid.uuid4().hex
    table_name = f"infra_users_test_{test_id}"

    with connect_database("USERS", "users-db-primary") as primary:
        primary.execute(
            f"""
            CREATE TABLE {table_name} (
                id TEXT PRIMARY KEY,
                payload TEXT NOT NULL
            )
            """
        )

        try:
            primary.execute(
                f"INSERT INTO {table_name} (id, payload) VALUES (%s, %s)",
                (test_id, "users replication verified"),
            )

            result = wait_for_replica(
                "users-db-standby",
                "USERS",
                table_name,
                test_id,
            )

            assert result == "users replication verified"

        finally:
            primary.execute(f"DROP TABLE IF EXISTS {table_name}")
