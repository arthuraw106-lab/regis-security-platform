# REGIS Deployment Runbook

## Prerequisites
- Docker 24+ and Docker Compose v2+
- Domain name with DNS A record pointing to server IP
- S3-compatible bucket for backups (AWS S3, MinIO, etc.)
- SMTP credentials for alerts (optional)

## Initial Setup

### 1. Generate Secrets
```bash
cd /home/ubuntu/regis/infra/compose

# Generate all required secrets
./generate-secrets.sh
```

### 2. Configure Environment
```bash
cp .env.example .env
# Edit .env with your values:
# REGIS_DOMAIN=regis.example.com
# ACME_EMAIL=admin@example.com
# POSTGRES_USER=regis
# POSTGRES_DB=regis
# BACKUP_BUCKET=regis-backups
# GRAFANA_ADMIN_USER=admin
```

### 3. Deploy
```bash
# Pull images
docker compose -f prod.yml pull

# Start stack
docker compose -f prod.yml up -d

# Verify
docker compose -f prod.yml ps
curl -f https://api.regis.example.com/api/v1/health
```

## Rolling Update
```bash
# Pull new images
docker compose -f prod.yml pull

# Restart services one by one (zero-downtime)
docker compose -f prod.yml up -d --no-deps api
docker compose -f prod.yml up -d --no-deps ws
docker compose -f prod.yml up -d --no-deps worker
docker compose -f prod.yml up -d --no-deps scheduler
docker compose -f prod.yml up -d --no-deps gateway
docker compose -f prod.yml up -d --no-deps mcp

# Verify
docker compose -f prod.yml ps
curl -f https://api.regis.example.com/api/v1/health
```

## Rollback
```bash
# Tag current images before update
docker tag regis/api:latest regis/api:previous
docker tag regis/ws:latest regis/ws:previous
# ... repeat for all services

# If rollback needed:
docker tag regis/api:previous regis/api:latest
docker compose -f prod.yml up -d --no-deps api
# ... repeat for all services
```

## Scaling
```bash
# Scale API workers
docker compose -f prod.yml up -d --scale api=3

# Scale workers
docker compose -f prod.yml up -d --scale worker=5
```

## Logs
```bash
# View logs
docker compose -f prod.yml logs -f api
docker compose -f prod.yml logs -f worker --tail=100

# Follow all logs
docker compose -f prod.yml logs -f
```

## Backup Verification
```bash
# Manual backup
docker compose -f prod.yml exec backup /backup.sh

# Restore drill (run monthly)
docker compose -f prod.yml exec backup /restore_drill.sh regis_backup_20240115_030000.sql.gz
```

## Troubleshooting

### Service Won't Start
```bash
# Check logs
docker compose -f prod.yml logs <service>

# Check resources
docker stats

# Check health
docker compose -f prod.yml ps
```

### Database Issues
```bash
# Connect to PostgreSQL
docker compose -f prod.yml exec postgres psql -U regis -d regis

# Check connections
SELECT * FROM pg_stat_activity;

# Check replication
SELECT * FROM pg_replication_slots;
```

### Redis Issues
```bash
# Connect to Redis
docker compose -f prod.yml exec redis redis-cli -a $REDIS_PASSWORD

# Check memory
INFO memory
```

### TLS Issues
```bash
# Check Caddy logs
docker compose -f prod.yml logs caddy

# Force certificate renewal
docker compose -f prod.yml exec caddy caddy reload --config /etc/caddy/Caddyfile
```

## Monitoring
- Grafana: https://grafana.regis.example.com
- Prometheus: https://prometheus.regis.example.com (internal)
- Metrics: https://api.regis.example.com/metrics

## Emergency Contacts
- Platform team: #regis-platform
- On-call: Check PagerDuty