#!/usr/bin/env bash
# Nightly backup of the database and the stored evidence. Run from cron as the deploy user:
#   0 2 * * * /srv/satark/app/deploy/backup.sh >> /srv/satark/backups/backup.log 2>&1
# Keep at least one copy OFF this server (rsync/rclone the backup folder elsewhere).
set -euo pipefail

BACKUP_DIR="${BACKUP_DIR:-/srv/satark/backups}"
KEEP_DAYS="${KEEP_DAYS:-14}"
DB_CONTAINER="${DB_CONTAINER:-satark-forensics-db-1}"
UPLOADS_VOLUME="${UPLOADS_VOLUME:-satark-forensics_sfic-uploads}"
stamp="$(date +%F_%H%M)"

mkdir -p "$BACKUP_DIR"
umask 077   # backups hold evidence and password hashes: owner-only

docker exec "$DB_CONTAINER" sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' | gzip > "$BACKUP_DIR/db-$stamp.sql.gz"
docker run --rm -v "$UPLOADS_VOLUME":/data:ro -v "$BACKUP_DIR":/backup alpine \
    tar czf "/backup/uploads-$stamp.tar.gz" -C /data .

# verify the archives are readable before pruning old ones
gzip -t "$BACKUP_DIR/db-$stamp.sql.gz"
tar --force-local -tzf "$BACKUP_DIR/uploads-$stamp.tar.gz" > /dev/null

find "$BACKUP_DIR" -name 'db-*.sql.gz' -mtime +"$KEEP_DAYS" -delete
find "$BACKUP_DIR" -name 'uploads-*.tar.gz' -mtime +"$KEEP_DAYS" -delete
echo "$(date -Is) backup ok: db-$stamp.sql.gz uploads-$stamp.tar.gz"
