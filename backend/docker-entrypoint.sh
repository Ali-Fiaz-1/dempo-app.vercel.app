#!/bin/sh
# Apply database migrations, load demo data (when SEED_DEMO_DATA=true), then start the API.
set -e

alembic upgrade head

if [ "${SEED_DEMO_DATA:-false}" = "true" ]; then
  python -m app.seed
fi

exec "$@"
