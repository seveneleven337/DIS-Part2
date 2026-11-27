#!/usr/bin/env bash

set -Eeuo pipefail

: "${POSTGRES_USER:?POSTGRES_USER is required}"
: "${POSTGRES_DB:?POSTGRES_DB is required}"
: "${REPLICATION_USER:?REPLICATION_USER is required}"
: "${REPLICATION_PASSWORD:?REPLICATION_PASSWORD is required}"
: "${REPLICATION_SLOTS:?REPLICATION_SLOTS is required}"

psql \
    --username "$POSTGRES_USER" \
    --dbname "$POSTGRES_DB" \
    --set ON_ERROR_STOP=1 \
    --set replication_user="$REPLICATION_USER" \
    --set replication_password="$REPLICATION_PASSWORD" \
    --set replication_slots="$REPLICATION_SLOTS" <<'SQL'

SELECT format(
    'CREATE ROLE %I WITH REPLICATION LOGIN PASSWORD %L',
    :'replication_user',
    :'replication_password'
)
WHERE NOT EXISTS (
    SELECT 1
    FROM pg_roles
    WHERE rolname = :'replication_user'
)
\gexec

SELECT format(
    'SELECT pg_create_physical_replication_slot(%L)',
    slot_name
)
FROM unnest(string_to_array(:'replication_slots', ',')) AS slots(slot_name)
WHERE NOT EXISTS (
    SELECT 1
    FROM pg_replication_slots
    WHERE slot_name = slots.slot_name
)
\gexec

SQL

echo "Replication role and slots are ready."