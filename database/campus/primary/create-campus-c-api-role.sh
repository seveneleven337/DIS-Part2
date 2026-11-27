#!/usr/bin/env bash

set -Eeuo pipefail

: "${POSTGRES_HOST:?POSTGRES_HOST is required}"
: "${POSTGRES_USER:?POSTGRES_USER is required}"
: "${POSTGRES_PASSWORD:?POSTGRES_PASSWORD is required}"
: "${POSTGRES_DB:?POSTGRES_DB is required}"
: "${CAMPUS_API_DB_USER:?CAMPUS_API_DB_USER is required}"
: "${CAMPUS_API_DB_PASSWORD:?CAMPUS_API_DB_PASSWORD is required}"

export PGPASSWORD="$POSTGRES_PASSWORD"

psql \
    --host "$POSTGRES_HOST" \
    --port 5432 \
    --username "$POSTGRES_USER" \
    --dbname "$POSTGRES_DB" \
    --set ON_ERROR_STOP=1 \
    --set api_user="$CAMPUS_API_DB_USER" \
    --set api_password="$CAMPUS_API_DB_PASSWORD" \
    --set database_name="$POSTGRES_DB" <<'SQL'

SELECT format(
    'CREATE ROLE %I LOGIN PASSWORD %L',
    :'api_user',
    :'api_password'
)
WHERE NOT EXISTS (
    SELECT 1
    FROM pg_roles
    WHERE rolname = :'api_user'
)
\gexec

SELECT format(
    'ALTER ROLE %I WITH LOGIN PASSWORD %L',
    :'api_user',
    :'api_password'
)
\gexec

SELECT format(
    'GRANT CONNECT ON DATABASE %I TO %I',
    :'database_name',
    :'api_user'
)
\gexec

GRANT USAGE, CREATE ON SCHEMA public TO :"api_user";

SQL

unset PGPASSWORD

echo "Campus C API database role is ready."
