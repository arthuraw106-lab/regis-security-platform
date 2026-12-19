# REGIS Rollback Runbook

## When to Rollback
- New deployment causes >5% error rate
- Latency p95 > 2s sustained for 5min
- Critical feature broken
- Security vulnerability in new image

## Decision Matrix
| Severity | Action |
|----------|--------|
| Critical (data loss, security) | Immediate rollback |
| High (major feature down) | Rollback within 15min |
| Medium (degraded performance) | Investigate first, rollback if no fix in 30min |
| Low (minor bug) | Hotfix or next deploy |

## Rollback Procedures

### 1. Application Rollback (Docker Images)
```bash
# Tag current as failed
docker tag regis/api:latest regis/api:failed-$(date +%Y%m%d-%H%M)
docker tag regis/ws:latest regis/ws:failed-$(date +%Y%m%d-%H%M)
# ... repeat for all services

# Restore previous
docker tag regis/api:previous regis/api:latest
docker tag regis/ws:previous regis/ws:latest
# ... repeat for all services

# Restart services
docker compose -f prod.yml up -d --no-deps api ws worker scheduler gateway mcp
```

### 2. Database Rollback (Migration)
```bash
# Check current revision
alembic current

# Downgrade one revision
alembic downgrade -1

# Verify
alembic current
pytest tests/ -q --tb=no
```

### 3. Full Stack Rollback (Point-in-Time Recovery)
```bash
# Stop application
docker compose -f prod.yml stop api ws worker scheduler gateway mcp

# Restore database from backup
./scripts/restore.sh regis_backup_20240115_030000.sql.gz

# Run migrations to ensure schema
alembic upgrade head

# Restart application
docker compose -f prod.yml start api ws worker scheduler gateway mcp
```

### 4. Configuration Rollback
```bash
# Restore previous .env
cp .env.previous .env

# Restart affected services
docker compose -f prod.yml up -d --no-deps api ws worker scheduler gateway mcp
```

## Verification Checklist
After rollback, verify:
- [ ] `/api/v1/health` returns 200
- [ ] `/api/v1/ready` returns 200
- [ ] Error rate < 1%
- [ ] Latency p95 < 500ms
- [ ] All services show healthy in `docker compose ps`
- [ ] Grafana dashboards show normal metrics

## Post-Rollback
1. Document incident in postmortem
2. Tag failed images for analysis
3. Create fix branch
4. Schedule re-deploy with fix

## Emergency Contacts
- Platform lead: @platform-lead
- Database admin: @dba
- Security team: @security (if security-related)