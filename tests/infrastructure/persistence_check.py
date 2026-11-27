import os
import sys
import time

import psycopg


# Only these databases accept writes.
PRIMARY_DATABASES = [
    ("USERS", "users-db-primary"),
    ("CATALOGUE", "catalogue-db-primary"),
    ("CAMPUS_A", "campus-a-db"),
    ("CAMPUS_B", "campus-b-db"),
    ("CAMPUS_C", "campus-c-db"),
]

# Verify data on all primary and physical replica databases.
ALL_DATABASES = [
    *PRIMARY_DATABASES,
    ("USERS", "users-db-standby"),
    ("CATALOGUE", "catalogue-db-replica-a"),
    ("CATALOGUE", "catalogue-db-replica-b"),
    ("CATALOGUE", "catalogue-db-replica-c"),
]

TABLE_NAME = "infra_persistence_markers"
MARKER_ID = "infra-persistence-check"
MARKER_VALUE = "persistent-data-verified"

CONNECT_TIMEOUT = 5
VERIFY_TIMEOUT = 90
RETRY_INTERVAL = 2


def connect(prefix, host):
    return psycopg.connect(
        host=host,
        port=5432,
        dbname=os.environ[f"{prefix}_DB_NAME"],
        user=os.environ[f"{prefix}_DB_USER"],
        password=os.environ[f"{prefix}_DB_PASSWORD"],
        connect_timeout=CONNECT_TIMEOUT,
        autocommit=True,
    )


def seed():
    for prefix, host in PRIMARY_DATABASES:
        with connect(prefix, host) as connection:
            connection.execute(
                f"""
                CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
                    marker_id TEXT PRIMARY KEY,
                    marker_value TEXT NOT NULL
                )
                """
            )

            connection.execute(
                f"""
                INSERT INTO {TABLE_NAME} (marker_id, marker_value)
                VALUES (%s, %s)
                ON CONFLICT (marker_id)
                DO UPDATE SET marker_value = EXCLUDED.marker_value
                """,
                (MARKER_ID, MARKER_VALUE),
            )

        print(f"Seeded: {host}", flush=True)

    print(
        "Persistence markers created on all five writable databases.",
        flush=True,
    )


def verify_database(prefix, host):
    deadline = time.monotonic() + VERIFY_TIMEOUT
    last_error = None

    while time.monotonic() < deadline:
        try:
            with connect(prefix, host) as connection:
                row = connection.execute(
                    f"""
                    SELECT marker_value
                    FROM {TABLE_NAME}
                    WHERE marker_id = %s
                    """,
                    (MARKER_ID,),
                ).fetchone()

                if row is not None and row[0] == MARKER_VALUE:
                    print(f"Persistence verified: {host}", flush=True)
                    return

                last_error = "Persistence marker not found or has an unexpected value."

        except Exception as error:
            last_error = str(error)

        time.sleep(RETRY_INTERVAL)

    raise RuntimeError(
        f"Persistence verification timed out for {host}. "
        f"Last error: {last_error}"
    )


def verify():
    failures = []

    for prefix, host in ALL_DATABASES:
        try:
            verify_database(prefix, host)
        except Exception as error:
            failures.append(f"{host}: {error}")

    if failures:
        raise RuntimeError(
            "Persistence verification failed:\n" + "\n".join(failures)
        )

    print(
        "Persistence verified successfully on all nine databases.",
        flush=True,
    )


def cleanup():
    failures = []

    # Drop tables only on writable databases.
    # PostgreSQL physical replication propagates these DROP statements
    # automatically to the standby and catalogue replicas.
    for prefix, host in PRIMARY_DATABASES:
        try:
            with connect(prefix, host) as connection:
                connection.execute(
                    f"DROP TABLE IF EXISTS {TABLE_NAME}"
                )

            print(f"Cleaned: {host}", flush=True)

        except Exception as error:
            failures.append(f"{host}: {error}")

    if failures:
        raise RuntimeError(
            "Cleanup failed:\n" + "\n".join(failures)
        )

    print(
        "Temporary persistence markers removed from all writable databases.",
        flush=True,
    )


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(
            "Usage: persistence_check.py seed|verify|cleanup"
        )

    phase = sys.argv[1]

    if phase == "seed":
        seed()
    elif phase == "verify":
        verify()
    elif phase == "cleanup":
        cleanup()
    else:
        raise SystemExit(f"Unknown phase: {phase}")
