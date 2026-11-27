#!/usr/bin/env bash

set -Eeuo pipefail

: "${PGDATA:=/var/lib/postgresql/data}"
: "${PRIMARY_HOST:?PRIMARY_HOST is required}"
: "${REPLICATION_USER:?REPLICATION_USER is required}"
: "${REPLICATION_PASSWORD:?REPLICATION_PASSWORD is required}"
: "${REPLICATION_SLOT:?REPLICATION_SLOT is required}"
: "${REPLICA_APPLICATION_NAME:?REPLICA_APPLICATION_NAME is required}"

POSTGRES_HOME="/var/lib/postgresql"
PGPASSFILE="${POSTGRES_HOME}/.pgpass"

echo "Preparing PostgreSQL replica: ${REPLICA_APPLICATION_NAME}"

install -d -o postgres -g postgres "$PGDATA"

touch "$PGPASSFILE"
chown postgres:postgres "$PGPASSFILE"
chmod 0600 "$PGPASSFILE"

if [[ ! -s "${PGDATA}/PG_VERSION" || ! -f "${PGDATA}/standby.signal" ]]; then

    echo "Initializing physical standby from ${PRIMARY_HOST}"

    find "$PGDATA" -mindepth 1 -maxdepth 1 -exec rm -rf {} +

    escaped_password=$(
        printf '%s' "$REPLICATION_PASSWORD" |
        sed -e 's/\\/\\\\/g' -e 's/:/\\:/g'
    )

    printf '%s:5432:*:%s:%s\n' \
        "$PRIMARY_HOST" \
        "$REPLICATION_USER" \
        "$escaped_password" > "$PGPASSFILE"

    chown postgres:postgres "$PGPASSFILE"
    chmod 0600 "$PGPASSFILE"

    until pg_isready -h "$PRIMARY_HOST" -p 5432 -d postgres; do
        echo "Waiting for primary database..."
        sleep 3
    done

    gosu postgres pg_basebackup \
        --dbname="host=${PRIMARY_HOST} port=5432 user=${REPLICATION_USER} application_name=${REPLICA_APPLICATION_NAME} passfile=${PGPASSFILE}" \
        --pgdata="$PGDATA" \
        --format=plain \
        --wal-method=stream \
        --write-recovery-conf \
        --slot="$REPLICATION_SLOT" \
        --progress \
        --verbose

    chown -R postgres:postgres "$PGDATA"

    echo "Physical standby initialized."
else
    echo "Existing physical standby detected. Preserving its data."
fi

exec /usr/local/bin/docker-entrypoint.sh postgres -c listen_addresses='*'