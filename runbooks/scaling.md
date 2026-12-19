# REGIS Scaling Runbook

## Scaling Targets

| Metric | Scale Up Threshold | Scale Down Threshold | Cooldown |
|--------|-------------------|---------------------|----------|
| API CPU | > 70% 5min | < 30% 15min | 5 min |
| API Memory | > 80% 5min | < 50% 15min | 5 min |
| API Latency p95 | > 1s 5min | < 300ms 15min | 5 min |
| Worker Queue Depth | > 50/tasks/worker | < 10/tasks/worker | 10 min |
| Redis Memory | > 80% | < 60% | 10 min |
| PG Connections | > 70% | < 50% | 10 min |

## Horizontal Scaling

### API / WebSocket
```bash
# Scale up
docker compose -f prod.yml up -d --scale api=5

# Scale down
docker compose -f prod.yml up -d --scale api=3

# Verify
docker compose -f prod.yml ps api
curl -f https://api.regis.example.com/api/v1/health
```

### Workers
```bash
# Scale up (CPU-bound tasks)
docker compose -f prod.yml up -d --scale worker=10

# Scale down
docker compose -f prod.yml up -d --scale worker=5

# Check queue depth
redis-cli -a $REDIS_PASSWORD LLEN "queue:tasks"
```

### Scheduler (Single Instance)
```bash
# Scheduler should run as single instance (leader election)
# Do NOT scale horizontally
# If needed, run passive standby:
docker compose -f prod.yml up -d scheduler-standby
```

## Vertical Scaling

### Increase Resources
```bash
# Edit prod.yml resource limits
# deploy:
#   resources:
#     limits:
#       cpus: '4'
#       memory: 4G

# Recreate with new limits
docker compose -f prod.yml up -d --force-recreate api
```

### Database Scaling
```bash
# Increase PostgreSQL resources
# In prod.yml: postgres deploy.resources.limits.memory: 16G

# Tune PostgreSQL config
docker compose -f prod.yml exec postgres psql -U regis -c "
    ALTER SYSTEM SET shared_buffers = '4GB';
    ALTER SYSTEM SET effective_cache_size = '12GB';
    ALTER SYSTEM SET maintenance_work_mem = '1GB';
    ALTER SYSTEM SET max_connections = 200;
    SELECT pg_reload_conf();
"
```

### Redis Scaling
```bash
# Increase Redis memory
# In prod.yml: redis command: --maxmemory 4gb

# Enable Redis Cluster (for > 10GB)
# Requires architecture change - see architecture docs
```

## Auto-Scaling (Future)

### Kubernetes HPA (when migrating to K8s)
```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: regis-api
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: regis-api
  minReplicas: 3
  maxReplicas: 20
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 70
  - type: Pods
    pods:
      metric:
        name: http_requests_per_second
      target:
        type: AverageValue
        averageValue: "100"
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 300
    scaleUp:
      stabilizationWindowSeconds: 60
```

## Load Testing Before Scaling

### Baseline Test
```bash
# Run load test at current scale
locust -f tests/load/locustfile.py \
  --host https://api.regis.example.com \
  --users 50 --spawn-rate 5 --run-time 5m --headless
```

### Scale Test
```bash
# Scale up
docker compose -f prod.yml up -d --scale api=5

# Re-run load test
locust -f tests/load/locustfile.py \
  --host https://api.regis.example.com \
  --users 50 --spawn-rate 5 --run-time 5m --headless

# Compare metrics
# Target: p95 < 500ms, error rate < 1%
```

## Capacity Planning

### Current Capacity (Single VPS, 8 vCPU / 32GB RAM)
| Service | Replicas | CPU/Replica | Memory/Replica | Max Throughput |
|---------|----------|-------------|----------------|----------------|
| API | 3 | 2 cores | 2 GB | 300 RPS |
| WS | 2 | 1 core | 1 GB | 10k connections |
| Worker | 5 | 2 cores | 2 GB | 50 tasks/s |
| Scheduler | 1 | 1 core | 1 GB | 1000 tasks/min |
| Gateway | 2 | 1 core | 1 GB | 200 RPS |

### Scaling Triggers
- **Daily traffic growth > 20%**: Plan scale within 1 week
- **Weekly traffic growth > 10%**: Plan scale within 2 weeks
- **Monthly traffic growth > 5%**: Plan scale within 1 month

### Pre-Scaling Checklist
- [ ] Load test confirms bottleneck
- [ ] Resource utilization > 70% sustained
- [ ] No quick fixes (query optimization, caching)
- [ ] Budget approved for additional resources
- [ ] Rollback plan documented

## Cost Optimization

### Right-Sizing
```bash
# Check actual utilization
docker stats --no-stream

# Reduce over-provisioned services
# If API CPU < 20% consistently:
docker compose -f prod.yml up -d --scale api=2
```

### Spot/Preemptible Instances
- Workers: Can use spot (stateless, restartable)
- API/WS/Gateway: Require on-demand (stateful connections)
- Scheduler: Single instance, on-demand

### Scheduled Scaling
```bash
# Scale down at night (if predictable low traffic)
# Cron: 0 2 * * * docker compose -f prod.yml up -d --scale api=2 --scale worker=2

# Scale up in morning
# Cron: 0 7 * * * docker compose -f prod.yml up -d --scale api=3 --scale worker=5
```

## Monitoring Scaling Events
```bash
# Grafana dashboard: REGIS Scaling Events
# Alerts:
# - Scaling event triggered
# - Max replicas reached
# - Scale down blocked by cooldown
```

## Emergency Scaling
```bash
# Maximum emergency scale (8 vCPU / 32GB host)
docker compose -f prod.yml up -d \
  --scale api=6 \
  --scale ws=3 \
  --scale worker=15 \
  --scale gateway=3 \
  --scale mcp=3

# Monitor resources closely!
docker stats --no-stream
watch -n 5 'docker compose -f prod.yml ps'
```