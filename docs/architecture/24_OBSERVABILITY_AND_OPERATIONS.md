# 24 — Observability and Operations

**Status:** DRAFT v0.1. **Depends on:** 05 (D-15), 11, 18, 22, 23. Thresholds below are **initial defaults to tune** after load tests. Goal: an administrator understands system state from dashboards/alerts without reading raw logs.

## 1. Signals
### 1.1 Logging
JSON structured logs (schema in doc 18 §1), levels with policy (`INFO` default prod; `DEBUG` opt-in per component/project with auto-expiry), redaction at emit, no bodies by default. Output to stdout → Docker log driver with rotation (size/age) → optional Loki-class shipper in P3. Retention: app logs 14 d (P2), security/audit logs per doc 07 audit retention. Log access is permission-gated.

### 1.2 Metrics (Prometheus naming; labels low-cardinality — never `user_id`, `request_id`)
| Area | Metrics |
|---|---|
| API | `http_requests_total{route,method,status}`, `http_request_duration_seconds{route}`, in-flight, rate-limited count |
| Orchestration | `regis_task_runs{state}`, `regis_nodes{state}`, `regis_claim_latency_seconds`, `regis_node_duration_seconds{agent_key}`, `regis_attempts_total{outcome,error_class}`, `regis_leases_reclaimed_total`, `regis_unknown_attempts` |
| Queue | `regis_queue_depth{priority_band}`, `regis_oldest_queued_age_seconds`, per-project running vs cap |
| Workers | heartbeats, concurrent attempts, restarts |
| Outbox/events | `regis_outbox_unpublished`, `regis_outbox_lag_seconds`, events written/sec, WS connections, replay requests, `snapshot_required` count, dropped slow clients |
| Gateway/providers | `regis_llm_requests_total{provider,model,status}`, latency (first-token, total), tokens in/out/cached, cost estimate, retries, refusals, fallbacks, breaker state, rate-limit waits |
| Hermes | instance health, capability/conformance status, 429/503 counts, concurrent runs, per-instance memory |
| MCP/tools | calls by tool/outcome, denied by reason, approval-required count, sandbox timeouts/OOM |
| Approvals | pending count, age of oldest pending, decision latency |
| Knowledge/retrieval | search latency, hybrid component latency, zero-result rate, import job status, review queue size/age, stale concepts count |
| Findings | open by severity, ageing, SLA breaches |
| Database | connections used/limit, query p95 (pg_stat_statements), locks/deadlocks, replication lag (P3), table/index sizes, bloat, WAL/archive lag, vacuum |
| Redis | memory, evicted keys, connected clients, pub/sub lag |
| Host/containers | CPU, memory, disk, IO, network, container restarts, OOM kills |
| Security | login failures, lockouts, authz denials, scope violations, `policy_violation` attempts, suspected_injection count, secret-redaction hits, audit chain verification status |
| Cost | tokens/cost per project/agent/model/day; budget burn rate |

### 1.3 Tracing
OpenTelemetry SDK in API, workers, Gateway, MCP; context propagation via W3C `traceparent` in internal HTTP calls (Hermes propagation **unverified**; correlate by `correlation_id` in attributes if not supported). Sampling: 100% errors, 10% success (configurable); spans carry correlation ids (doc 18). Backend: Tempo/Jaeger-class in P3; in P2 optional or short-retention local.

## 2. Health checks
| Endpoint/Check | Meaning |
|---|---|
| `/health/live` | process alive (no dependencies) |
| `/health/ready` | can serve: DB reachable, migrations at expected head, Redis optional (degraded OK), required secrets loaded |
| Worker health | heartbeat table + `/metrics`; readiness = can claim (DB) and reach Hermes pool |
| Hermes health | `/health`, authenticated `/health/detailed`, `/v1/capabilities`, conformance check (doc 09 §5) |
| Provider health | active probe + passive error-rate (doc 10) |
| Queue health | oldest queued age, claim rate vs arrival |
| Outbox health | lag and unpublished count |
| Backup health | last successful backup age, WAL archive lag, restore-test age |
Compose healthchecks use `live`; load balancer/ops use `ready`.

## 3. Dashboards (Grafana, provisioned as code in `infra/observability/`)
1. **Executive/Ops overview:** system status tiles (API, workers, Hermes, providers, DB, Redis, backups), active runs, queue depth/age, error rate, cost today vs budget.
2. **Orchestration:** run/node state counts, claim latency, retries, `unknown` attempts, lease reclaims, per-project caps utilization, longest-running attempts.
3. **Providers & models:** request rate, errors by kind, latency p50/p95, refusal/fallback rates, tokens, cost, breaker states, rate-limit pressure.
4. **Hermes runtime:** instance health, concurrent runs, 429/503, memory/CPU, conformance status.
5. **Events/real-time:** outbox lag, WS connections, replay/snapshot rates, dropped clients.
6. **Database:** connections, slow queries, locks, size growth, WAL/archive, vacuum.
7. **Security:** auth failures, denials, scope violations, policy violations, injection observations, audit chain status.
8. **Knowledge & quality:** search latency/zero-result rate, import status, review queue age, stale concepts, retrieval canary recall, agent eval scores over time.
9. **Cost & usage:** per project/agent/model/day, burn rate projections.
10. **Host/containers:** resource usage, restarts, OOM, disk forecast.
Each dashboard panel links to the relevant runbook entry.

## 4. Alerts (Alertmanager-style; severity → channel)
| Alert | Initial condition | Sev | Runbook |
|---|---|---|---|
| API down / ready failing | `ready` fails 2 min | P1 | RB-01 |
| DB connections > 85% | 5 min | P2 | RB-02 |
| Disk > 85% (any volume) / forecast < 14 d | — | P2 | RB-03 |
| Backup stale | last success > 26 h or WAL lag > 15 min | P1 | RB-04 |
| Outbox lag | > 30 s for 5 min | P2 | RB-05 |
| Oldest queued node age | > 10 min with free capacity | P2 | RB-06 |
| `unknown` attempts present | > 0 for 15 min | P2 | RB-07 |
| Lease reclaim spike | > N/min | P2 | RB-08 |
| Worker/Hermes crash loop | ≥ 3 restarts/10 min | P1 | RB-09 |
| Hermes conformance failure | any | P1 | RB-10 |
| Provider error rate | > 20% for 5 min or breaker open | P2 | RB-11 |
| Fallback/policy violation | any `policy_violation` | P1 | RB-12 |
| Budget burn | > 80% of project/org monthly budget | P3 | RB-13 |
| Approval waiting too long | pending > 24 h (configurable) | P3 | RB-14 |
| Auth attack pattern | failed logins spike / lockouts | P2 | RB-15 |
| Audit chain verification failed | any | P1 | RB-16 |
| Secret-redaction hit in output scan | any | P1 | RB-17 |
| Cert expiry | < 14 d | P2 | RB-18 |
| Knowledge import failure / stale canon | consecutive failures | P3 | RB-19 |
Alert routing: email/chat webhook/pager (operator-configured). Each alert has an owner, runbook link, and auto-resolve criteria. Alert tests run in staging (inject faults).

## 5. SLIs/SLOs (initial proposals)
API availability 99.5% monthly (single VPS reality); API p95 latency < 500 ms for non-search routes; claim latency p95 < 5 s when capacity free; event delivery p95 < 2 s from commit to client; search p95 < 500 ms; zero cross-project leakage events (hard objective); backup freshness ≤ 24 h. Error budget policy: exceeding budget freezes feature releases until reliability work completes.

## 6. Operations runbooks (`docs/runbooks/`)
RB-01…RB-19 per alert, plus: onboarding a provider, rotating secrets/master key, adding Hermes pool, handling an `unknown` attempt, revoking a compromised API key/skill, restoring from backup, upgrading Hermes, investigating suspected injection, data deletion request, incident response (security) with evidence preservation, capacity review monthly, access review quarterly.

## 7. Admin experience
Admin console (`/admin`): live health board (all checks above with status/age), queue and worker views, provider/Hermes status with last conformance result, job monitor (imports, re-embedding, retention, backups), feature flags, configuration viewer (secrets masked), error occurrence groups (doc 18 `error_occurrence`), usage/cost, user/session management, audit verify. Admin actions are audited.

## 8. Retention and housekeeping jobs
Outbox purge (7 d), expired sessions, event partitions (create ahead, archive old), log rotation, stale embeddings cleanup, attempt snapshots expiry (30 d), memory expiry, evidence retention per project, usage rollups (hourly/daily), vacuum/analyze scheduling, audit export to off-host WORM.

## 9. Acceptance criteria (excerpt)
- Injecting each fault in doc 18 §7 and in doc 22 §8 results in the mapped alert firing within its window and the dashboard panel showing the condition.
- An operator can identify the cause of a stuck run using only dashboards + the debug console (usability drill).
- Metrics cardinality test: no label contains unbounded identifiers.
- Backup staleness alert fires in staging when the job is disabled.
- Health `ready` correctly reports degraded when Redis is down but DB up (and recovers).
