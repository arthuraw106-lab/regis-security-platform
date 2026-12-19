# 05 — Technology Selection and Decisions

**Status:** DRAFT v0.1 — decisions are *recommendations with rationale*. **Version numbers and library maintenance status have NOT yet been verified** (see "Verification debt" at the end). No version is stated here on purpose; the coding agent pins exact versions after verification (ADR-0002).

**Decision statuses:** `Recommended` (proceed unless contradicted), `Provisional` (depends on a verification item), `Open` (needs owner input).

---

## D-01 Agent runtime: Hermes Agent behind a REGIS adapter — `Provisional`
- **Why:** meets the brief; provides agent loop, tools, MCP, streaming, run lifecycle API (doc 04).
- **Constraints:** treated as an opaque per-node runtime; REGIS owns orchestration, memory governance, approvals, skill governance, provider policy.
- **Alternatives considered:** (a) build a bespoke agent loop on provider SDKs — most control, highest build cost, loses Hermes' tool/skill ecosystem; (b) LangGraph/other frameworks — would duplicate REGIS orchestration and bring their own state model.
- **Exit strategy:** the `RuntimeAdapter` interface (doc 04 §6) lets a second runtime (e.g., a minimal in-house loop) be added without touching the orchestrator.
- **Blocked on:** Q-01 (confirm which Hermes), V-01…V-14.

## D-02 Backend language/framework: Python + FastAPI + Pydantic — `Recommended`
- **Why:** async I/O fits many concurrent provider/SSE streams; Pydantic gives schema validation we need for agent output validation and API contracts; Hermes itself is Python-based, easing adapter work.
- **Alternatives:** Node/NestJS (shares types with frontend, weaker AI/security tooling), Go (excellent concurrency, slower iteration, thinner AI ecosystem).
- **Rules:** strict typing (mypy/pyright), no business logic in route handlers, async DB access.

## D-03 System of record: PostgreSQL — `Recommended`
- **Why:** transactions for execution state, row-level locking (`SELECT … FOR UPDATE SKIP LOCKED`) for leases, JSONB for flexible payloads, FTS, pgvector, mature backup tooling.
- **Row-Level Security:** evaluate for project isolation as defense-in-depth *in addition to* application-layer checks (decision pending prototype; RLS with connection pooling needs care with session variables).
- **Alternatives:** MySQL (weaker JSONB/FTS/vector story), a document DB (weak relational integrity for audit/approvals).

## D-04 ORM/migrations: SQLAlchemy 2.x (async) + Alembic — `Recommended`
- **Why:** explicit transactions, mature migrations. **Rule:** no autogenerate-and-forget; every migration reviewed and tested with upgrade/downgrade on a populated fixture.

## D-05 Semantic retrieval: pgvector inside PostgreSQL — `Recommended` (initial)
- **Why:** one datastore, transactional consistency with source records, simple backups; adequate for the initial knowledge base size on one VPS.
- **Trigger to revisit:** index build time, recall/latency SLOs missed, or embeddings exceeding RAM budget → evaluate a dedicated vector store (Qdrant, etc.).
- **Rules:** embedding model + dimension recorded per row; re-embedding is a versioned job; hybrid retrieval = FTS + vector + graph expansion, fused with a documented ranking function (doc 14).
- **Verify:** supported index types and limits on the chosen PostgreSQL/pgvector versions.

## D-06 Full-text search: PostgreSQL FTS (+ trigram) — `Recommended`
- **Persian:** PostgreSQL has no built-in Persian dictionary configuration. Plan: normalization layer (Arabic/Persian character unification, ZWNJ handling, digits) applied at index and query time, `simple` configuration + trigram indexes, with vector search covering semantic gaps. **Open research:** evaluate a Persian stemmer/analyzer and OpenSearch only if recall tests (doc 25) fail.

## D-07 Knowledge graph: relational adjacency model in PostgreSQL — `Recommended`
- **Why:** concepts/relationships/provenance/versioning/review state must be transactional and auditable; recursive CTEs handle the traversals REGIS needs (parent/child, related weaknesses→mitigations).
- **Alternatives:** Neo4j (strong traversal, extra operational burden and a second source of truth), Apache AGE (graph extension; maturity/compatibility must be verified before adoption). Revisit if traversal depth/size exceeds CTE performance.

## D-08 Execution state & job system: PostgreSQL-authoritative, leased workers — `Recommended`
- **Design:** `execution_node` rows carry state + `lease_owner` + `lease_expires_at`; workers claim with `FOR UPDATE SKIP LOCKED`; heartbeats extend leases; expired leases are reclaimed by a reaper that reconciles with the runtime (doc 04 F4) before any retry.
- **Events:** transactional **outbox** table written in the same transaction as state changes; a relay publishes to Redis pub/sub for live fan-out; consumers dedupe by `(aggregate_id, seq)`.
- **Redis role:** pub/sub fan-out, rate-limit counters, short-lived caches, optional wake-up signals. **Never** the source of truth.
- **Alternatives considered:** Celery (mature, but its broker/result state would duplicate or contradict PostgreSQL state, and DAG semantics/pausing/recovery would be bolted on); Dramatiq/arq (simpler, same duplication concern); Postgres-native queue libraries (fit the model — **evaluate maintenance status** before choosing build-vs-adopt); Temporal (best-in-class durable workflows, heavy for a single VPS — **recorded as the horizontal-scale path**, not the initial choice).
- **Status:** build-vs-adopt for the lease queue is `Provisional` pending a small spike (doc 11).

## D-09 Real-time transport: WebSocket with sequence-based replay — `Provisional` (Q-07)
- **Why WebSocket:** matches brief (`/ws/v1/projects/{project_id}`), supports multiplexed subscriptions (project + node + approvals) and future presence.
- **Replay design:** every event has a per-project monotonically increasing `seq`; client reconnects with `last_seq`; server replays from the persisted event log; if the gap exceeds retention, server sends `resync_required` and client refetches snapshot via REST.
- **Alternative:** SSE (simpler, auto-reconnect with `Last-Event-ID`, works through more proxies; server→client only). If the product never needs client→server messages over the socket (commands go over REST), SSE is a legitimate simplification. Owner preference requested.

## D-10 Frontend: Next.js (App Router) + TypeScript + Tailwind — `Recommended`
- **Components:** Radix-based primitives (e.g., shadcn/ui pattern) for accessibility; TanStack Query for server state; Zustand only for ephemeral UI/live-event state; **React Flow (xyflow)** for the workflow visualizer; a graph library suited to large graphs (e.g., Cytoscape.js) for the knowledge-graph explorer — **verify** current licenses/versions.
- **Rules:** browser never holds provider keys or Hermes keys; all calls go through the REGIS API; strict CSP; no `dangerouslySetInnerHTML` for model or imported content.
- **Persian/RTL:** logical CSS properties, `dir` handling per text node, bidi-safe rendering for mixed English/Persian terms, Persian-capable monospace/UI fonts bundled locally (no third-party font CDN at runtime).
- **Visual identity:** cyberpunk theme as design tokens with an enforced contrast baseline (WCAG AA); "high-readability" mode toggle.

## D-11 AuthN/AuthZ: built-in, OIDC-ready — `Recommended` (initial)
- **AuthN:** Argon2id password hashing, server-side sessions in secure HttpOnly SameSite cookies, TOTP MFA, optional OIDC provider interface. **AuthZ:** RBAC (org + project roles) enforced in a central policy layer, with every query project-scoped.
- **Alternatives:** Keycloak/Authentik (more features, more operational weight; adopt when SSO/SCIM becomes a requirement).

## D-12 Secrets: application-level envelope encryption — `Recommended`
- Provider credentials encrypted with per-record data keys wrapped by a master key supplied via a root-only file/secret mount (never in the repo/env dump). Frontend never receives secrets, only masked metadata. KMS/Vault support behind an interface for future scale.

## D-13 Sandboxing of workers/tools: containers with default-deny egress — `Recommended` (details Provisional on V-05)
- Non-root, read-only root FS, dropped capabilities, `no-new-privileges`, seccomp default profile, CPU/memory/pids limits, per-run tmpfs, egress through an allowlisting proxy (this is also the SSRF control point). Evaluate a stronger isolation runtime (e.g., gVisor) for any tool that executes untrusted content.
- **Rule:** static analysis only in v1 — no execution of analyzed code.

## D-14 Reverse proxy/TLS: Caddy (default), Nginx (alternative) — `Recommended`
- Caddy: automatic certificate management, simple config for a single VPS. Nginx acceptable if the operator prefers it. Both must terminate TLS, set security headers, enforce body-size limits, and rate-limit at the edge.

## D-15 Observability: OpenTelemetry instrumentation + Prometheus + Grafana + structured JSON logs — `Recommended`
- Single-VPS profile: Prometheus + Grafana + log files with rotation (Loki optional). Scale profile: add Loki/Tempo or a managed backend. Correlation IDs (`request_id`, `project_id`, `task_run_id`, `node_attempt_id`, `hermes_run_id`) in every log line, span, and event.

## D-16 Packaging/deployment: Docker + Docker Compose (single VPS) — `Recommended`
- Profiles: dev, single-VPS prod, scale-out (doc 23). Compose is acceptable initially; the scale profile re-targets the same images to an orchestrator.

---

## Rejected or deferred (with reasons)
| Item | Decision | Reason |
|---|---|---|
| Local model hosting/GPU | Rejected for initial scope | Brief mandates API-only inference. |
| Kubernetes at launch | Deferred | Operational cost not justified for one VPS. |
| Autonomous offensive tooling | Rejected | Violates defensive boundaries (brief §8). |
| Trusting AI output as knowledge | Rejected | Brief Pillar B; enforced by review state machine (doc 13). |

## Verification debt (must be paid before ADR-0002 "version pins")
1. Current stable versions and EOL dates: Python, FastAPI, Pydantic, SQLAlchemy, Alembic, PostgreSQL, pgvector, Redis, Next.js, React, Tailwind, Caddy.
2. pgvector index types/limits on the chosen PostgreSQL major version.
3. Maintenance status and licenses of: queue library candidates, React Flow, Cytoscape.js, any Persian NLP library.
4. Redis licensing/fork posture (license changes affected Redis distributions; confirm the chosen distribution and consider Valkey-compatible alternatives).
5. Whether PostgreSQL RLS is compatible with the chosen pooling strategy.
