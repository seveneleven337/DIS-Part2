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

escape_pgpass_field() {
    printf '%s' "$1" |
        sed -e 's/\\/\\\\/g' -e 's/:/\\:/g'
}

echo "Preparing PostgreSQL replica: ${REPLICA_APPLICATION_NAME}"

install -d -o postgres -g postgres "$PGDATA"
install -d -o postgres -g postgres "$POSTGRES_HOME"

# Always refresh the password file.
# Existing replicas also need this file to reconnect after container restarts.
escaped_host="$(escape_pgpass_field "$PRIMARY_HOST")"
escaped_user="$(escape_pgpass_field "$REPLICATION_USER")"
escaped_password="$(escape_pgpass_field "$REPLICATION_PASSWORD")"

temporary_passfile="${PGPASSFILE}.tmp"

umask 077

printf '%s:5432:*:%s:%s\n' \
    "$escaped_host" \
    "$escaped_user" \
    "$escaped_password" > "$temporary_passfile"

chown postgres:postgres "$temporary_passfile"
chmod 0600 "$temporary_passfile"
mv -f "$temporary_passfile" "$PGPASSFILE"

echo "Replication password file prepared."

if [[ ! -s "${PGDATA}/PG_VERSION" || ! -f "${PGDATA}/standby.signal" ]]; then

    echo "Initializing physical standby from ${PRIMARY_HOST}"

    find "$PGDATA" -mindepth 1 -maxdepth 1 -exec rm -rf {} +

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