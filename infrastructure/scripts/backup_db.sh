#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="${1:-./backups}"
mkdir -p "$BACKUP_DIR"
TIMESTAMP="$(date +%Y%m%d_%H%M%S)"
OUT_FILE="${BACKUP_DIR}/ssnsnuc_${TIMESTAMP}.dump"

echo "Backing up PostgreSQL database to ${OUT_FILE}..."
pg_dump -Fc "${DATABASE_URL_SYNC:?DATABASE_URL_SYNC must be set}" > "$OUT_FILE"
echo "Backup complete: ${OUT_FILE}"
