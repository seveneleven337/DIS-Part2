#!/usr/bin/env bash

# Restore a backup made by backup.sh.
#
#   infrastructure/scripts/restore.sh backups/<timestamp> [service ...]
#
# With no services given, all five databases are restored. The APIs and
# workers are stopped first so nothing writes during the restore, then
# started again. Standbys and replicas pick the restored data up through
# streaming replication.
#
# Restoring only some databases can leave them out of step with the rest,
# e.g. a campus loan for a user that no longer exists. Restoring a campus
# also brings back its old outbox rows; peers ignore event ids they have
# already seen and older availability versions, so a resend is harmless.

set -Eeuo pipefail

if [[ $# -lt 1 ]]; then
    echo "Usage: $0 <backup-dir> [service ...]" >&2
    exit 1
fi

backup_dir="$1"
shift

if [[ $# -gt 0 ]]; then
    databases=("$@")
else
    databases=(
        users-db-primary
        catalogue-db-primary
        campus-a-db
        campus-b-db
        campus-c-db
    )
fi

for service in "${databases[@]}"; do
    if [[ ! -s "${backup_dir}/${service}.dump" ]]; then
        echo "Missing ${backup_dir}/${service}.dump" >&2
        exit 1
    fi
done

APP_SERVICES=(
    users-api
    catalogue-api
    campus-a-api
    campus-b-api
    campus-c-api
    campus-a-worker
    campus-b-worker
    campus-c-worker
)

echo "Stopping APIs and workers..."
docker compose stop "${APP_SERVICES[@]}"

restart_apps() {
    echo "Starting APIs and workers..."
    docker compose start "${APP_SERVICES[@]}"
}
trap restart_apps EXIT

for service in "${databases[@]}"; do
    echo "Restoring ${service}..."

    docker exec -i "library-${service}" sh -c \
        'pg_restore --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" --clean --if-exists --single-transaction --exit-on-error' \
        < "${backup_dir}/${service}.dump"
done

echo "Restore finished."
