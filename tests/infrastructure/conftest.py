import json
import os
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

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


def api_request(path, method="GET", payload=None, token=None):
    headers = {}
    data = None

    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"

    if token is not None:
        headers["Authorization"] = f"Bearer {token}"

    request = Request(
        gateway_url(path),
        data=data,
        headers=headers,
        method=method,
    )

    try:
        with urlopen(request, timeout=15) as response:
            if response.status == 204:
                return response.status, None

            return response.status, json.loads(response.read())

    except HTTPError as error:
        body = error.read().decode("utf-8")

        try:
            parsed_body = json.loads(body)
        except json.JSONDecodeError:
            parsed_body = {"detail": body}

        return error.code, parsed_body
