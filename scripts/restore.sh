#!/bin/bash
# REGIS Restore Script
# Restores database from S3 backup

set -euo pipefail

BACKUP_FILE="${1:-}"
S3_PREFIX="${BACKUP_S3_PREFIX:-s3://regis-backups}"
BACKUP_DIR="/backups"

if [ -z "${BACKUP_FILE}" ]; then
    echo "Usage: $0 <backup-file-name>"
    echo "Available backups:"
    aws s3 ls "${S3_PREFIX}/" | grep "regis_backup_" | awk '{print $4}'
    exit 1
fi

echo "Starting restore of ${BACKUP_FILE} at $(date -u)"

# Download from S3
LOCAL_FILE="${BACKUP_DIR}/${BACKUP_FILE}"
aws s3 cp "${S3_PREFIX}/${BACKUP_FILE}" "${LOCAL_FILE}"

# Verify download
if [ ! -f "${LOCAL_FILE}" ]; then
    echo "ERROR: Backup file not downloaded"
    exit 1
fi

# Decompress
gunzip -c "${LOCAL_FILE}" > "${LOCAL_FILE%.gz}"

# Restore to database
pg_restore \
    --host="${PGHOST:-postgres}" \
    --port="${PGPORT:-5432}" \
    --username="${PGUSER:-regis}" \
    --dbname="${PGDATABASE:-regis}" \
    --no-password \
    --clean \
    --if-exists \
    --no-owner \
    --no-privileges \
    --jobs=4 \
    "${LOCAL_FILE%.gz}"

# Run migrations to ensure schema is current
alembic upgrade head

echo "Restore completed at $(date -u)"