#!/usr/bin/env bash

# Load the mock data into a running stack (about a minute).
#
#   SEED_PASSWORD='...' infrastructure/scripts/seed.sh
#
# SEED_PASSWORD becomes the password of every mock account (12+ chars).
# If it isn't set, the script asks for it. Each service loads only its own
# database; see backend/shared/library_backend/mock_data.py. Running it
# again does nothing.

set -Eeuo pipefail

if [[ -z "${SEED_PASSWORD:-}" ]]; then
    read -r -s -p "Password for the mock accounts (12+ characters): " SEED_PASSWORD
    echo
fi

export SEED_PASSWORD

docker compose exec -T -e SEED_PASSWORD users-api python -m backend.users.seed
docker compose exec -T catalogue-api python -m backend.catalogue.seed

for campus in a b c; do
    docker compose exec -T "campus-${campus}-api" python -m backend.campus.seed
done

echo "Mock data loaded. Demo logins: admin@unilib.test, librarian.a@unilib.test,"
echo "librarian.b@unilib.test, librarian.c@unilib.test, student1@unilib.test"
