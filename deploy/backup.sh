#!/bin/sh
# Back up the Vulntrack database and private evidence files of the `vulntrack` compose project.
# Usage: ./deploy/backup.sh [target-dir]   (default: ./backups)
# Restore: see README.md, section "Sao lưu và khôi phục".
set -eu

TARGET="${1:-./backups}"
STAMP="$(date +%Y%m%d-%H%M%S)"
COMPOSE="docker compose"
DB_USER="${POSTGRES_USER:-vulntrack}"
DB_NAME="${POSTGRES_DB:-vulntrack}"

mkdir -p "$TARGET"
umask 077  # dumps contain unpatched vulnerabilities: owner-only permissions

echo "Database -> $TARGET/vulntrack-db-$STAMP.dump"
$COMPOSE exec -T db pg_dump -U "$DB_USER" -d "$DB_NAME" --format=custom --no-owner > "$TARGET/vulntrack-db-$STAMP.dump"

echo "Evidence -> $TARGET/vulntrack-files-$STAMP.tar.gz"
$COMPOSE exec -T web tar -C /data/private -czf - . > "$TARGET/vulntrack-files-$STAMP.tar.gz"

echo "Done. Copy both files off this machine and keep them encrypted."
