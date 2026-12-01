#!/bin/sh
# Daily backup of the database and audio files.
# cron: 0 3 * * * /opt/suylo/scripts/backup.sh
# Old archives are not removed automatically — rotate them with your own policy.
set -eu
cd "$(dirname "$0")/.."
DEST=${BACKUP_DIR:-./backups}
STAMP=$(date +%Y%m%d-%H%M)
mkdir -p "$DEST"
docker compose exec -T db pg_dump -U suylo -Fc suylo > "$DEST/db-$STAMP.dump"
tar -czf "$DEST/audio-$STAMP.tar.gz" data/audio
echo "backup done: $DEST/db-$STAMP.dump, $DEST/audio-$STAMP.tar.gz"
