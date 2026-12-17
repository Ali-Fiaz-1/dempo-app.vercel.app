#!/bin/sh
# Restore a DEMPO backup into the database (replaces everything in it).
#   sh restore.sh /backups/dempo-2026-12-17_020000.sql.gz
# Stop the backend first (docker compose stop backend) so nothing writes while the data is replaced.
# Uses the PG* environment variables. Set CONFIRM=yes to skip the question.
set -eu
FILE="${1:?usage: restore.sh <backup file .sql.gz>}"
[ -f "$FILE" ] || { echo "No such file: $FILE" >&2; exit 1; }
DB="${PGDATABASE:-dempo}"
if [ "${CONFIRM:-}" != "yes" ]; then
  printf 'This replaces ALL data in database %s with %s. Type yes to go on: ' "$DB" "$FILE"
  read -r answer
  [ "$answer" = "yes" ] || { echo "Cancelled."; exit 1; }
fi
psql -v ON_ERROR_STOP=1 -q "$DB" -c 'DROP SCHEMA public CASCADE; CREATE SCHEMA public;'
# a dump made by a newer pg_dump may set options an older server does not know (transaction_timeout): leave that line out
gunzip -c "$FILE" | grep -v '^SET transaction_timeout' | psql -v ON_ERROR_STOP=1 -q "$DB"
echo "restored $FILE into $DB"
