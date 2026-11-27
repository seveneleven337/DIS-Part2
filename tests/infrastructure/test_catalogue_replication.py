
import uuid

import pytest

from conftest import connect_database, wait_for_replica


REPLICAS = [
    "catalogue-db-replica-a",
    "catalogue-db-replica-b",
    "catalogue-db-replica-c",
]


def test_catalogue_primary_replicates_to_all_campuses():
    test_id = uuid.uuid4().hex
    table_name = f"infra_catalogue_test_{test_id}"

    with connect_database("CATALOGUE", "catalogue-db-primary") as primary:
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
                (test_id, "catalogue replication verified"),
            )

            for replica in REPLICAS:
                result = wait_for_replica(
                    replica,
                    "CATALOGUE",
                    table_name,
                    test_id,
                )

                assert result == "catalogue replication verified", (
                    f"Unexpected result from {replica}"
                )

        finally:
            primary.execute(f"DROP TABLE IF EXISTS {table_name}")
