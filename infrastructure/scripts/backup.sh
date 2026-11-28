#!/usr/bin/env bash

# Dump the five writable databases into backups/<timestamp>/.
# Standbys and replicas are copies of the primaries, so they aren't dumped.
#
#   infrastructure/scripts/backup.sh [output-dir]

set -Eeuo pipefail

DATABASES=(
    users-db-primary
    catalogue-db-primary
    campus-a-db
    campus-b-db
    campus-c-db
)

out_dir="${1:-backups/$(date -u +%Y%m%dT%H%M%SZ)}"
mkdir -p "$out_dir"

for service in "${DATABASES[@]}"; do
    container="library-${service}"
    file="${out_dir}/${service}.dump"

    echo "Dumping ${service}..."

    # Custom format (-Fc) so restore.sh can use pg_restore --clean.
    docker exec "$container" sh -c \
        'pg_dump --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" --format=custom' \
        > "$file"

    if [[ ! -s "$file" ]]; then
        echo "Dump of ${service} is empty." >&2
        exit 1
    fi
done

echo "Backup written to ${out_dir}"
