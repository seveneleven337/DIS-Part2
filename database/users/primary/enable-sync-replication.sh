#!/usr/bin/env bash

# Turns on synchronous replication once the standby is streaming.
# It can't be in postgresql.conf from the start: the init scripts run
# before any standby exists, so their commits would wait forever.

set -Eeuo pipefail

: "${POSTGRES_HOST:?POSTGRES_HOST is required}"
: "${POSTGRES_USER:?POSTGRES_USER is required}"
: "${POSTGRES_PASSWORD:?POSTGRES_PASSWORD is required}"
: "${POSTGRES_DB:?POSTGRES_DB is required}"
: "${SYNC_STANDBY_NAME:?SYNC_STANDBY_NAME is required}"
: "${SYNC_STANDBY_WAIT_SECONDS:=120}"

export PGPASSWORD="$POSTGRES_PASSWORD"

run_psql() {
    psql \
        --host "$POSTGRES_HOST" \
        --port 5432 \
        --username "$POSTGRES_USER" \
        --dbname "$POSTGRES_DB" \
        --set ON_ERROR_STOP=1 \
        --no-align \
        --tuples-only \
        "$@"
}

deadline=$((SECONDS + SYNC_STANDBY_WAIT_SECONDS))

until [[ "$(run_psql --set name="$SYNC_STANDBY_NAME" <<'SQL'
SELECT count(*)
FROM pg_stat_replication
WHERE application_name = :'name'
  AND state = 'streaming';
SQL
)" == "1" ]]; do
    if (( SECONDS >= deadline )); then
        echo "Standby ${SYNC_STANDBY_NAME} did not start streaming in time." >&2
        exit 1
    fi

    echo "Waiting for standby ${SYNC_STANDBY_NAME}..."
    sleep 2
done

run_psql --set name="$SYNC_STANDBY_NAME" <<'SQL'
SELECT format('ALTER SYSTEM SET synchronous_standby_names = %L', :'name')
\gexec

SELECT pg_reload_conf();
SQL

unset PGPASSWORD

echo "Synchronous replication to ${SYNC_STANDBY_NAME} is on."
