#!/bin/bash
# REGIS Backup Script
# Performs logical backup using pg_dump and uploads to S3-compatible storage

set -euo pipefail

BACKUP_DIR="/backups"
TIMESTAMP=$(date -u +"%Y%m%d_%H%M%S")
BACKUP_FILE="regis_backup_${TIMESTAMP}.sql.gz"
S3_PREFIX="${BACKUP_S3_PREFIX:-s3://regis-backups}"

# Ensure backup directory exists
mkdir -p "${BACKUP_DIR}"

echo "Starting backup at $(date -u)"

# Perform logical backup
pg_dump \
    --host="${PGHOST:-postgres}" \
    --port="${PGPORT:-5432}" \
    --username="${PGUSER:-regis}" \
    --dbname="${PGDATABASE:-regis}" \
    --no-password \
    --format=custom \
    --compress=9 \
    --file="${BACKUP_DIR}/${BACKUP_FILE%.gz}.dump"

# Compress
gzip "${BACKUP_DIR}/${BACKUP_FILE%.gz}.dump"

# Verify backup
if [ ! -f "${BACKUP_DIR}/${BACKUP_FILE}" ]; then
    echo "ERROR: Backup file not created"
    exit 1
fi

BACKUP_SIZE=$(stat -c%s "${BACKUP_DIR}/${BACKUP_FILE}")
echo "Backup created: ${BACKUP_FILE} (${BACKUP_SIZE} bytes)"

# Upload to S3
if command -v aws &> /dev/null; then
    aws s3 cp "${BACKUP_DIR}/${BACKUP_FILE}" "${S3_PREFIX}/${BACKUP_FILE}" \
        --storage-class STANDARD_IA \
        --metadata "regis-version=${REGIS_VERSION:-unknown},timestamp=${TIMESTAMP}"
    echo "Backup uploaded to ${S3_PREFIX}/${BACKUP_FILE}"
else
    echo "WARNING: aws CLI not available, backup stored locally only"
fi

# Cleanup old local backups (keep last 7 days)
find "${BACKUP_DIR}" -name "regis_backup_*.sql.gz" -mtime +7 -delete

# Record backup success metric (if Prometheus pushgateway available)
if [ -n "${PUSHGATEWAY_URL:-}" ]; then
    cat <<EOF | curl --data-binary @- "${PUSHGATEWAY_URL}/metrics/job/regis_backup/instance/$(hostname)"
regis_backup_last_success_timestamp $(date +%s)
regis_backup_size_bytes ${BACKUP_SIZE}
regis_backup_duration_seconds $(($(date +%s) - START_TIME))
EOF
fi

echo "Backup completed at $(date -u)"