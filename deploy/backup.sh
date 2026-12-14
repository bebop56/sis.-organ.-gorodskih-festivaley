#!/usr/bin/env bash
# FestCity: резервная копия PostgreSQL и загруженных файлов (ПР14).
set -euo pipefail

ENV_FILE="${ENV_FILE:-/etc/festcity/festcity.env}"
BACKUP_DIR="${BACKUP_DIR:-/var/backups/festcity}"
KEEP_DAYS="${KEEP_DAYS:-14}"
STAMP="$(date +%F_%H%M%S)"

set -a
# shellcheck disable=SC1090
. "$ENV_FILE"
set +a

mkdir -p "$BACKUP_DIR"
DB_FILE="$BACKUP_DIR/festcity_db_$STAMP.dump"
MEDIA_FILE="$BACKUP_DIR/festcity_media_$STAMP.tar.gz"

PGPASSWORD="$POSTGRES_PASSWORD" pg_dump \
    -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" \
    -Fc -d "$POSTGRES_DB" > "$DB_FILE"
tar -czf "$MEDIA_FILE" -C "$(dirname "$DJANGO_MEDIA_ROOT")" \
    "$(basename "$DJANGO_MEDIA_ROOT")"
chmod 0600 "$DB_FILE" "$MEDIA_FILE"
find "$BACKUP_DIR" -type f -mtime "+$KEEP_DAYS" -delete

echo "Backup created:"
ls -lh "$DB_FILE" "$MEDIA_FILE"
