#!/usr/bin/env bash
set -euo pipefail

DUMP_FILE="${1:?Usage: restore_db.sh <path-to-dump>}"
echo "Restoring PostgreSQL database from ${DUMP_FILE}..."
pg_restore --clean --if-exists -d "${DATABASE_URL_SYNC:?DATABASE_URL_SYNC must be set}" "$DUMP_FILE"
echo "Restore complete."
