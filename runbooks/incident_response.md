# REGIS Incident Response Runbook

## Severity Levels

### SEV-1: Critical (All-hands)
- Complete service outage
- Data breach/loss
- Security compromise
- **Response**: Immediate, all-hands, page on-call

### SEV-2: Major (Urgent)
- Partial outage affecting core features
- Error rate > 10%
- Latency p95 > 5s
- **Response**: Page on-call, team mobilized within 15min

### SEV-3: Minor (High Priority)
- Degraded performance
- Non-critical feature broken
- Error rate 1-10%
- **Response**: Team notified, fix within 4 hours

### SEV-4: Low (Scheduled)
- Minor bug
- Cosmetic issue
- **Response**: Next sprint

## Incident Flow

```
DETECT → TRIAGE → MITIGATE → RESOLVE → POSTMORTEM
```

### 1. Detect
- Alert from Prometheus/Grafana
- User report
- Synthetic monitoring failure
- Log anomaly

### 2. Triage (First 5 min)
- Acknowledge alert
- Determine severity
- Assign Incident Commander (IC)
- Create incident channel: `#incident-<date>-<short-desc>`
- Set status page

### 3. Mitigate (First 30 min)
- Implement workaround
- Rollback if recent deploy
- Scale resources
- Enable circuit breakers
- Communicate to stakeholders

### 4. Resolve
- Root cause analysis
- Implement fix
- Deploy fix
- Verify fix
- Close incident

### 5. Postmortem (Within 48 hours)
- Timeline
- Root cause
- Impact
- Action items
- Share with team

## Common Scenarios

### Database Connection Exhaustion
**Symptoms**: `remaining connection slots reserved for non-replication superuser connections`
**Mitigation**:
```bash
# Check connections
docker compose -f prod.yml exec postgres psql -U regis -c "SELECT count(*) FROM pg_stat_activity;"

# Kill idle connections
docker compose -f prod.yml exec postgres psql -U regis -c "
    SELECT pg_terminate_backend(pid)
    FROM pg_stat_activity
    WHERE state = 'idle' AND state_change < now() - interval '10 minutes';
"

# Increase max_connections temporarily
docker compose -f prod.yml exec postgres psql -U regis -c "ALTER SYSTEM SET max_connections = 200; SELECT pg_reload_conf();"
```

### Redis OOM
**Symptoms**: `OOM command not allowed when used memory > 'maxmemory'`
**Mitigation**:
```bash
# Check memory
docker compose -f prod.yml exec redis redis-cli -a $REDIS_PASSWORD INFO memory

# Flush non-critical caches
docker compose -f prod.yml exec redis redis-cli -a $REDIS_PASSWORD FLUSHDB

# Increase maxmemory
docker compose -f prod.yml exec redis redis-cli -a $REDIS_PASSWORD CONFIG SET maxmemory 4gb
```

### API High Latency
**Symptoms**: p95 > 2s, queue buildup
**Mitigation**:
```bash
# Scale API
docker compose -f prod.yml up -d --scale api=5

# Scale workers
docker compose -f prod.yml up -d --scale worker=10

# Check slow queries
docker compose -f prod.yml exec postgres psql -U regis -c "
    SELECT query, mean_exec_time, calls
    FROM pg_stat_statements
    ORDER BY mean_exec_time DESC
    LIMIT 10;
"
```

### Gateway Provider Failures
**Symptoms**: High fallback/refusal rate
**Mitigation**:
```bash
# Check provider status
curl -H "Authorization: Bearer $TOKEN" https://api.regis.example.com/api/v1/gateway/providers

# Disable failing provider
curl -X PATCH -H "Authorization: Bearer $TOKEN" \
  https://api.regis.example.com/api/v1/gateway/providers/openai \
  -d '{"enabled": false}'

# Check circuit breakers
curl -H "Authorization: Bearer $TOKEN" https://api.regis.example.com/api/v1/gateway/circuit-breakers
```

## Communication Templates

### Initial Notification
```
🚨 INCIDENT: <title>
Severity: SEV-<1-4>
Impact: <description>
IC: @<name>
Channel: #incident-<date>-<desc>
Status: Investigating
```

### Status Update (every 15 min for SEV-1/2)
```
🔄 UPDATE: <title>
Status: Investigating/Mitigating/Resolving
Progress: <what's been done>
Next steps: <what's next>
ETA: <estimate>
```

### Resolution
```
✅ RESOLVED: <title>
Root cause: <summary>
Fix: <what was deployed>
Impact duration: <start> to <end>
Postmortem: <link>
```

## Tools
- `regis doctor` - Health checks
- `docker compose -f prod.yml ps` - Service status
- Grafana dashboards - Metrics
- Loki/Grafana - Logs
- `scripts/verify_acceptance.py` - Automated checks

## Escalation
| Time | SEV-1 | SEV-2 | SEV-3 |
|------|-------|-------|-------|
| 0 min | Page IC | Page IC | Notify team |
| 15 min | Page Platform Lead | Page Platform Lead | - |
| 30 min | Page VP Eng | - | - |
| 1 hour | Page CTO | Page VP Eng | Page IC |

## Postmortem Template
See `runbooks/postmortem_template.md`