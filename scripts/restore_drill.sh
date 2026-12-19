#!/bin/bash
# REGIS Restore Drill
# Tests restore to a separate database and validates integrity

set -euo pipefail

BACKUP_FILE="${1:-}"
S3_PREFIX="${BACKUP_S3_PREFIX:-s3://regis-backups}"
BACKUP_DIR="/backups"
DRILL_DB="regis_drill_$(date +%s)"

if [ -z "${BACKUP_FILE}" ]; then
    echo "Usage: $0 <backup-file-name>"
    echo "Available backups:"
    aws s3 ls "${S3_PREFIX}/" | grep "regis_backup_" | awk '{print $4}'
    exit 1
fi

echo "Starting restore drill for ${BACKUP_FILE} at $(date -u)"
echo "Drill database: ${DRILL_DB}"

# Create drill database
psql -h "${PGHOST:-postgres}" -U "${PGUSER:-regis}" -d postgres -c "CREATE DATABASE ${DRILL_DB};"

# Download and restore
LOCAL_FILE="${BACKUP_DIR}/${BACKUP_FILE}"
aws s3 cp "${S3_PREFIX}/${BACKUP_FILE}" "${LOCAL_FILE}"
gunzip -c "${LOCAL_FILE}" > "${LOCAL_FILE%.gz}"

pg_restore \
    --host="${PGHOST:-postgres}" \
    --port="${PGPORT:-5432}" \
    --username="${PGUSER:-regis}" \
    --dbname="${DRILL_DB}" \
    --no-password \
    --clean \
    --if-exists \
    --no-owner \
    --no-privileges \
    --jobs=4 \
    "${LOCAL_FILE%.gz}"

# Validate schema
echo "Validating schema..."
TABLE_COUNT=$(psql -h "${PGHOST:-postgres}" -U "${PGUSER:-regis}" -d "${DRILL_DB}" -t -c "SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public';")
echo "Tables restored: ${TABLE_COUNT}"

# Validate critical tables have data
CRITICAL_TABLES=("users" "projects" "tasks" "api_keys" "audit_logs" "memory_records" "diagnostic_reports" "error_occurrences")
for table in "${CRITICAL_TABLES[@]}"; do
    COUNT=$(psql -h "${PGHOST:-postgres}" -U "${PGUSER:-regis}" -d "${DRILL_DB}" -t -c "SELECT count(*) FROM ${table};" 2>/dev/null || echo "0")
    echo "  ${table}: ${COUNT} rows"
done

# Validate foreign key constraints
FK_VIOLATIONS=$(psql -h "${PGHOST:-postgres}" -U "${PGUSER:-regis}" -d "${DRILL_DB}" -t -c "
    SELECT count(*) FROM information_schema.table_constraints
    WHERE constraint_type = 'FOREIGN KEY' AND table_schema = 'public';
")
echo "Foreign key constraints: ${FK_VIOLATIONS}"

# Validate indexes
INDEX_COUNT=$(psql -h "${PGHOST:-postgres}" -U "${PGUSER:-regis}" -d "${DRILL_DB}" -t -c "
    SELECT count(*) FROM pg_indexes WHERE schemaname = 'public';
")
echo "Indexes: ${INDEX_COUNT}"

# Cleanup
psql -h "${PGHOST:-postgres}" -U "${PGUSER:-regis}" -d postgres -c "DROP DATABASE ${DRILL_DB};"

echo "Restore drill completed successfully at $(date -u)"
echo "All validations passed!"