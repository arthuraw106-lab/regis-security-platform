# 23 — Infrastructure and Deployment

**Status:** DRAFT v0.1. **Depends on:** 03, 04, 05, 20 §7/§13, 22. All sizing numbers are **planning assumptions, not measurements**; they must be replaced by load-test results (V-09, task P7-LOAD in doc 26). No claim is made that one VPS handles unlimited agents.

## 1. Deployment profiles
| Profile | Purpose | Topology |
|---|---|---|
| **P1 Development** | Local dev/CI | Docker Compose on a laptop; stub LLM provider; one Hermes container (or stub runtime); seeded fixtures; no TLS; ports bound to localhost |
| **P2 Single-VPS production** | Initial release | One Linux VPS; Docker Compose; Caddy TLS; PostgreSQL+pgvector, Redis, API, WS gateway, workers, Gateway, MCP server, tool-sandbox runner, Hermes container(s), Prometheus/Grafana, backup job |
| **P3 Scale-out** | Future | Separate hosts/pools: stateless API/WS/Gateway behind load balancer; worker pool; Hermes pool (per project affinity); managed/replicated PostgreSQL (primary + replica); Redis HA; object storage for evidence/backups; centralized logs/traces; orchestrator (Kubernetes or Nomad-class) re-using the same images; Temporal-class workflow engine evaluated (D-08) |

## 2. P2 service map (Compose)
| Service | Replicas | Network | Notes |
|---|---|---|---|
| `caddy` | 1 | `edge` + `app` | Only service publishing 80/443; security headers, body limits, rate limit |
| `api` | 2 | `app` | FastAPI, stateless |
| `ws` | 1–2 | `app` | WS gateway (can be same image, different command) |
| `worker` | 2 | `app`, `runtime` | Execution workers (claim/lease), ingestion, report jobs; concurrency per worker configurable |
| `scheduler` | 1 | `app` | Reaper, outbox relay (advisory-lock leader), imports, retention jobs |
| `gateway` | 1 | `app`, `runtime`, `egress` | LLM Gateway; only holder of provider secrets; egress allowlist to provider hosts |
| `mcp` | 1–2 | `app`, `runtime` | REGIS MCP server |
| `toolrunner` | 1–N | `sandbox` | Skill/analyzer sandboxes; no network |
| `hermes-<project-class>` | N (per project/pool) | `runtime` only | Private; per-profile key; pinned image digest; non-root, RO FS |
| `postgres` | 1 | `data` | pgvector enabled; volume; not published |
| `redis` | 1 | `data` | ACL/password; not published; persistence optional (non-authoritative) |
| `egressproxy` | 1 | `app`, `egress` | Allowlisting forward proxy for fetches (SSRF control) |
| `prometheus`, `grafana`, `node-exporter`, `cadvisor`-class | 1 | `obs` | Grafana behind Caddy with auth and IP allowlist |
| `backup` | cron | `data` | pg dump/WAL archive/evidence rsync to off-host |

**Networks:** `edge` (Internet-facing proxy only), `app`, `runtime` (workers/gateway/MCP ↔ Hermes; **no Internet route**), `data` (DB/Redis), `sandbox` (toolrunner, no route out), `egress` (gateway + egress proxy only), `obs`. Compose `internal: true` for networks with no external access.

**Container hardening baseline (all app images):** non-root UID, read-only root FS + tmpfs where needed, `cap_drop: [ALL]`, `no-new-privileges`, seccomp default, CPU/memory/pids limits, healthchecks, pinned image digests, no Docker socket mounts, secrets via mounted files (`/run/secrets/*`), `restart: unless-stopped`.

Illustrative fragment (shape only; real files are produced by the coding agent in `infra/compose/`):
```yaml
services:
  hermes-proj-a:
    image: regis/hermes@sha256:<pinned>
    networks: [runtime]
    read_only: true
    cap_drop: [ALL]
    security_opt: ["no-new-privileges:true"]
    mem_limit: 2g
    pids_limit: 256
    secrets: [hermes_api_key_proj_a]
    volumes: ["hermes_state_proj_a:/data"]   # isolated per project
networks:
  runtime: { internal: true }
```

## 3. Host baseline (P2)
Ubuntu LTS (or equivalent), unattended security updates, SSH key-only + non-root admin, firewall default-deny (allow 22 from admin IPs, 80/443), fail2ban-class protection, time sync, disk encryption if provider supports, separate volume for DB and for evidence, monitoring agent, log rotation, swap sized modestly (avoid DB swapping), kernel/sysctl hardening checklist in doc 20 §13. Docker daemon rootful vs rootless: rootless preferred where compatible (verify with sandbox needs).

## 4. Capacity planning (assumptions → starting point)
**Assumptions A-CAP:** ≤ 10 named users; ≤ 10 concurrent node attempts globally; ≤ 5 active projects concurrently; knowledge base ≤ 200 k chunks (embeddings); evidence store ≤ 100 GB; LLM inference external.
**Starting VPS (to be validated):** 8 vCPU, 32 GB RAM, 400 GB NVMe SSD, 1 Gbps. Rough RAM budget guess: PostgreSQL 6–8 GB (shared_buffers/work_mem tuned), Redis 1 GB, API+WS+scheduler 3 GB, workers 4 GB, Gateway/MCP 2 GB, Hermes instances 2 GB each × ≤ 4 = 8 GB (**unmeasured — V-09**), observability 3 GB, OS/headroom 4 GB. If measurements exceed budget, reduce concurrency caps before adding features.
**Bottlenecks and handling:**
| Resource | Risk | Control |
|---|---|---|
| CPU | analyzers, embedding preprocessing, parsers | cap analyzer concurrency; run heavy jobs with `nice`/cgroup limits |
| RAM | Hermes instances, vector index, PG caches | per-container limits, cap Hermes instances, ANN index memory estimate before build |
| Storage | evidence, snapshots, embeddings, logs, backups | quotas per project, retention jobs, alerts at 70/85% |
| Network | provider latency, repo fetch | timeouts, egress proxy limits |
| DB connections | API+workers+Gateway+MCP | pool budgets (sum < `max_connections` − reserve), PgBouncer if RLS-compatible |
| Worker concurrency | CPU/RAM + Hermes `max_concurrent_runs` (default 10) | global cap config; backpressure |
| Provider rate limits | shared keys | token buckets, per-project fair share, queueing |
| API cost | runaway agents | budgets (doc 11 §6), alerts, monthly caps |
Scaling signals (move toward P3): sustained CPU > 70%, p95 claim latency > 5 s, DB connection saturation, Hermes capacity exhaustion, disk growth projections < 60 days.

## 5. Configuration and secrets
12-factor style typed settings; non-secret config in env/config files per profile; secrets only as mounted files (Docker secrets/`.env` excluded from VCS); master key file root-only; first-run bootstrap creates the initial admin via one-time token printed to the operator console; no default credentials; config validation at start (fail fast, with clear messages); `regis doctor` command checks (ports, secrets present, DB reachability, Hermes conformance, disk space, clock skew).

## 6. Backup and recovery
| Item | Method | Frequency | Retention | Test |
|---|---|---|---|---|
| PostgreSQL | base backup + WAL archiving (PITR), plus nightly logical dump of critical schemas | WAL continuous; base daily | 14 d daily + 8 weekly (configurable) | quarterly restore drill: verify row counts, audit hash chain, sample RLS/isolation tests |
| Evidence/object store | encrypted incremental sync with checksums | daily | follows project retention | restore + checksum compare |
| Hermes state volumes | snapshot (treated as sensitive, low priority) | weekly | 7 d | optional |
| Config/secrets | encrypted vault export (offline) | on change | versioned | restore drill |
| Redis | not backed up (rebuildable) | — | — | verify cold start works |
Backups encrypted before leaving host; keys stored separately; off-host destination with immutability/versioning where available. **RPO target (assumption):** ≤ 5 min for DB; **RTO target:** ≤ 4 h on single VPS with a documented runbook. Recovery runbook steps: provision host → restore secrets → restore PG (PITR to timestamp) → restore evidence → start data services → run migrations check → start app → run smoke suite → reconcile in-flight attempts (reaper) → verify audit chain.

## 7. Upgrade and rollback
- **Release artifact:** versioned images (digest-pinned) + migration set + compose files + release notes + SBOM.
- **Procedure:** (1) take backup & record versions; (2) pull images; (3) run migration in *expand* phase (backward-compatible) with the migrator role; (4) rolling restart: `api` first (2 replicas, one at a time), then `ws`, `worker` (drain: stop claiming, finish/lease-release attempts), `scheduler`, `gateway`, `mcp`; (5) smoke tests; (6) contract phase migration in a later release.
- **Worker drain:** `SIGTERM` → stop claiming, finish current attempts up to `drain_timeout_s` (default 120 s), otherwise leave leases to expire for reaper reconciliation (safe by design, doc 11 §5).
- **Hermes upgrades:** separate procedure: new pinned image → contract test suite against staging instance → blue/green per project pool → drain old.
- **Rollback:** application rollback by redeploying previous digests (valid while only expand-phase migrations ran); DB rollback only via PITR restore if a destructive migration was applied (hence expand/contract discipline and pre-upgrade backup mandatory).
- **Zero-downtime:** best-effort for API; brief WS reconnect storms handled by jittered reconnect (doc 22).

## 8. TLS, DNS, domains
Caddy automatic certificates (ACME) with HSTS; DNS CAA recommended; separate subdomains: `app.` (UI/API), `grafana.` (restricted). Admin endpoints never routed publicly. WS over `wss`.

## 9. Environments and promotion
dev → CI (ephemeral compose, full test suite incl. security/migration) → staging (P2-like, real providers with low budget optional) → production. Infrastructure files and runbooks live in `infra/` and `docs/runbooks/` (doc 06).

## 10. Acceptance criteria (excerpt)
- Fresh P2 install from docs on a clean VPS reaches a green `regis doctor` and smoke suite.
- From the Internet, only 80/443 respond; DB/Redis/Hermes/Gateway/MCP ports are unreachable (external port-scan test).
- Hermes container has no route to the Internet (egress test from inside).
- Restore drill achieves stated RPO/RTO on a staging copy; audit chain verifies.
- Rolling upgrade with an in-flight run leaves no attempt in an inconsistent state.
