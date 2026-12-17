#!/bin/sh
# DEMPO database backup (NFR-06): a compressed pg_dump, keeping the newest KEEP_DAYS days.
#   sh backup.sh          make one backup now
#   sh backup.sh loop     make one every day at BACKUP_HOUR (what the backup container does)
# Uses the PG* environment variables (PGHOST, PGUSER, PGPASSWORD, PGDATABASE). Files go to BACKUP_DIR (default /backups).
set -eu
DIR="${BACKUP_DIR:-/backups}"
KEEP="${KEEP_DAYS:-7}"

backup_once() {
  mkdir -p "$DIR"
  file="$DIR/dempo-$(date +%Y-%m-%d_%H%M%S).sql.gz"
  # write to a temporary name first so a half-written file is never taken for a backup
  pg_dump --no-owner --no-privileges "${PGDATABASE:-dempo}" | gzip > "$file.part"
  mv "$file.part" "$file"
  find "$DIR" -name 'dempo-*.sql.gz' -mtime +"$((KEEP - 1))" -delete
  echo "backup written: $file ($(wc -c < "$file") bytes); kept $(ls "$DIR"/dempo-*.sql.gz | wc -l) files"
}

if [ "${1:-}" = "loop" ]; then
  while true; do
    if [ "$(date +%H)" = "${BACKUP_HOUR:-02}" ] && ! ls "$DIR"/dempo-"$(date +%Y-%m-%d)"_*.sql.gz >/dev/null 2>&1; then
      backup_once || echo "backup FAILED" >&2
    fi
    sleep 600
  done
else
  backup_once
fi
