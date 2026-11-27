import os
import time

import psycopg


def database_config(prefix):
    return {
        "dbname": os.environ[f"{prefix}_DB_NAME"],
        "user": os.environ[f"{prefix}_DB_USER"],
        "password": os.environ[f"{prefix}_DB_PASSWORD"],
    }


def connect_database(prefix, host):
    return psycopg.connect(
        host=host,
        port=5432,
        connect_timeout=5,
        autocommit=True,
        **database_config(prefix),
    )


def wait_for_replica(host, prefix, table_name, test_id, timeout=45):
    deadline = time.monotonic() + timeout
    last_error = None

    while time.monotonic() < deadline:
        try:
            with connect_database(prefix, host) as connection:
                result = connection.execute(
                    f"SELECT payload FROM {table_name} WHERE id = %s",
                    (test_id,),
                ).fetchone()

                if result:
                    return result[0]

        except Exception as error:
            last_error = error

        time.sleep(1)

    raise AssertionError(
        f"Replication timeout for {host}. Last error: {last_error}"
    )


def gateway_url(path=""):
    base_url = os.environ.get("GATEWAY_URL", "http://nginx").rstrip("/")
    return f"{base_url}/{path.lstrip('/')}"
