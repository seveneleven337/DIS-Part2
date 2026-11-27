#!/bin/bash

set -euo pipefail

: "${POSTGRES_HOST:?POSTGRES_HOST is required}"
: "${POSTGRES_USER:?POSTGRES_USER is required}"
: "${POSTGRES_PASSWORD:?POSTGRES_PASSWORD is required}"
: "${POSTGRES_DB:?POSTGRES_DB is required}"
: "${CATALOGUE_API_DB_USER:?CATALOGUE_API_DB_USER is required}"
: "${CATALOGUE_API_DB_PASSWORD:?CATALOGUE_API_DB_PASSWORD is required}"

export PGPASSWORD="${POSTGRES_PASSWORD}"

echo "Waiting for Catalogue PostgreSQL primary..."

until pg_isready \
    --host="${POSTGRES_HOST}" \
    --username="${POSTGRES_USER}" \
    --dbname="${POSTGRES_DB}" \
    --quiet
do
    sleep 2
done

echo "Creating or updating Catalogue API database role..."

psql \
    --host="${POSTGRES_HOST}" \
    --username="${POSTGRES_USER}" \
    --dbname="${POSTGRES_DB}" \
    --set=ON_ERROR_STOP=1 \
    --set=api_user="${CATALOGUE_API_DB_USER}" \
    --set=api_password="${CATALOGUE_API_DB_PASSWORD}" \
    --set=database_name="${POSTGRES_DB}" <<'SQL'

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

GRANT CONNECT ON DATABASE :"database_name" TO :"api_user";

GRANT USAGE, CREATE ON SCHEMA public TO :"api_user";

SQL

unset PGPASSWORD

echo "Catalogue API database role configured successfully."
