#!/bin/sh
# Container entrypoint: bring the database schema up to date, load demo data
# (skipped automatically if already present), then start the agent worker.
set -e

# DDL should go over a direct connection, not Neon's pooler, when one is available.
MIGRATION_URL="${DATABASE_URL_UNPOOLED:-$DATABASE_URL}"

echo "Running database migrations..."
DATABASE_URL="$MIGRATION_URL" alembic -c /app/shared/src/shared/alembic.ini upgrade head

if [ "${SEED_DEMO_DATA:-true}" = "true" ]; then
  echo "Seeding demo data..."
  DATABASE_URL="$MIGRATION_URL" python -m shared.db.seed
fi

exec python main.py "$@"
