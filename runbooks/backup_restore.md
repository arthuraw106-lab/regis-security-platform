# REGIS Backup & Restore Runbook

## Backup Strategy

### Automated Backups
- **Frequency**: Daily at 03:00 UTC
- **Method**: `pg_dump` custom format + compression
- **Retention**: 30 days local, 1 year S3 (Glacier)
- **Verification**: Monthly restore drill

### Backup Components
| Component | Method | Schedule | Retention |
|-----------|--------|----------|-----------|
| PostgreSQL | pg_dump (custom) | Daily 03:00 UTC | 30d local, 1yr S3 |
| Redis | RDB snapshot | Every 60 min | 7 days |
| Config/Secrets | Git (encrypted) | On change | Indefinite |
| Docker Images | Registry | On deploy | 10 versions |

### Backup Locations
- **Local**: `/backups` on host (mounted to backup container)
- **Remote**: S3 bucket `s3://regis-backups/<domain>/`

## Backup Procedures

### Manual Backup
```bash
# Trigger immediate backup
docker compose -f prod.yml exec backup /backup.sh

# Verify backup created
aws s3 ls s3://regis-backups/regis.example.com/ | tail -5
```

### Backup Verification
```bash
# Check backup size (should be > 1MB for non-empty DB)
aws s3api head-object --bucket regis-backups --key regis.example.com/regis_backup_20240115_030000.sql.gz

# Run restore drill (monthly)
./scripts/restore_drill.sh regis_backup_20240115_030000.sql.gz
```

## Restore Procedures

### Point-in-Time Recovery (PITR)
```bash
# 1. Stop application writes
docker compose -f prod.yml stop api ws worker scheduler gateway mcp

# 2. Restore base backup
./scripts/restore.sh regis_backup_20240115_030000.sql.gz

# 3. Apply WAL files (if using WAL-G)
wal-g backup-fetch LATEST /var/lib/postgresql/data

# 4. Start PostgreSQL and replay WAL
docker compose -f prod.yml start postgres

# 5. Run migrations
alembic upgrade head

# 6. Restart application
docker compose -f prod.yml start api ws worker scheduler gateway mcp
```

### Full Restore from S3
```bash
# Download latest backup
aws s3 cp s3://regis-backups/regis.example.com/regis_backup_20240115_030000.sql.gz /backups/

# Restore
./scripts/restore.sh regis_backup_20240115_030000.sql.gz
```

### Partial Restore (Single Table)
```bash
# Extract table from backup
pg_restore --list backup.dump | grep users
pg_restore -t users -d regis_restore backup.dump

# Copy to production
psql -d regis -c "TRUNCATE users;"
pg_dump -t users regis_restore | psql -d regis
```

## Restore Drill (Monthly)
```bash
# Run automated restore drill
./scripts/restore_drill.sh regis_backup_20240115_030000.sql.gz

# Expected output:
# - Drill database created
# - All tables restored
# - Row counts match
# - Foreign keys valid
# - Indexes present
# - Drill database dropped
```

## Disaster Recovery Scenarios

### Scenario 1: Single Node Failure
- **RTO**: 5 minutes
- **RPO**: 24 hours (last backup)
- **Action**: Restore from latest backup on new node

### Scenario 2: Data Corruption
- **RTO**: 30 minutes
- **RPO**: 1 hour (WAL replay)
- **Action**: PITR to before corruption

### Scenario 3: Region Outage
- **RTO**: 2 hours
- **RPO**: 24 hours
- **Action**: Restore to new region from S3

### Scenario 4: Ransomware/Deletion
- **RTO**: 4 hours
- **RPO**: 24 hours
- **Action**: Restore from immutable S3 backup (Object Lock)

## Monitoring Backup Health
```bash
# Check last backup timestamp
curl -s https://api.regis.example.com/metrics | grep backup_last_success

# Alert if no backup in 25 hours
# Prometheus rule: regis_backup_last_success_timestamp < (time() - 86400)
```

## Security
- Backups encrypted at rest (S3 SSE-KMS)
- Backups encrypted in transit (TLS)
- Access restricted to backup role
- Object Lock enabled for compliance

## Testing Schedule
| Test | Frequency | Owner |
|------|-----------|-------|
| Automated backup | Daily | Cron |
| Restore drill | Monthly | Platform team |
| Full DR test | Quarterly | Platform + Eng |
| Ransomware simulation | Semi-annual | Security + Platform |