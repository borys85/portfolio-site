#!/usr/bin/env bash
# Daily backup of the production SQLite database (Docker volume).
# Uses sqlite3 .backup to get a consistent copy of the live DB.
# Installed via cron: /etc/cron.d/portfolio-site-backup
set -euo pipefail

DB_SRC="/var/lib/docker/volumes/portfolio-site_db_data/_data/leads.db"
BACKUP_DIR="/opt/backups/portfolio-site"
RETENTION_DAYS=30
LOCK_FILE="/tmp/portfolio-site-backup.lock"

if [ ! -f "$DB_SRC" ]; then
    echo "$(date '+%F %T') ERROR: $DB_SRC not found" >&2
    exit 1
fi

# Prevent overlapping runs (in case cron fires while previous run is slow)
exec 9>"$LOCK_FILE"
if ! flock -n 9; then
    echo "$(date '+%F %T') SKIP: another backup is already running"
    exit 0
fi

mkdir -p "$BACKUP_DIR"
STAMP="$(date +%Y%m%d-%H%M%S)"
DEST="$BACKUP_DIR/leads-$STAMP.db"

# .backup copies the DB through SQLite's backup API — safe against concurrent writes
sqlite3 "$DB_SRC" ".backup '$DEST'"

# Verify the archive is readable and not empty
TABLES="$(sqlite3 "$DEST" "SELECT count(*) FROM sqlite_master WHERE type='table';")"
if [ "$TABLES" -eq 0 ]; then
    echo "$(date '+%F %T') ERROR: backup $DEST contains no tables" >&2
    rm -f "$DEST"
    exit 1
fi

# Retention: drop backups older than RETENTION_DAYS
find "$BACKUP_DIR" -name 'leads-*.db' -mtime +"$RETENTION_DAYS" -delete

echo "$(date '+%F %T') OK: $DEST ($(stat -c%s "$DEST") bytes, tables=$TABLES)"