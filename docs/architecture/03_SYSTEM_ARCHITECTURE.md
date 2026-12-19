# 03 — System Architecture

**Status:** DRAFT v0.1. Built on assumptions A-01…A-08 (doc 00). **Depends on:** 04, 05. **Feeds:** all other documents.

## 1. Architectural principles

1. **PostgreSQL is the single source of truth** for all durable state (execution, approvals, findings, knowledge, audit). Redis and Hermes hold only reconstructible or opaque state.
2. **Enforce, don't instruct.** Scope, permission, approval and egress rules are enforced in code at tool/gateway boundaries, never by prompts.
3. **Everything external is untrusted:** repositories, imported documents, web content, tool output, model output.
4. **Modular monolith first.** One deployable backend with strict module boundaries, plus separate worker and runtime containers. Modules communicate only through declared interfaces and domain events; extraction into services must be possible without redesign.
5. **Human-in-the-loop by construction:** state machines contain explicit `waiting_approval` states; no code path can skip them.
6. **Project isolation everywhere:** every row, cache key, file path, vector, memory and event carries `org_id` + `project_id` and is filtered centrally.

## 2. Context and container view

```mermaid
flowchart TB
  subgraph Browser
    UI[Next.js UI]
  end
  subgraph Edge
    PX[Caddy: TLS, headers, rate limit]
  end
  subgraph REGIS_App[REGIS application plane]
    API[API service FastAPI]
    RT[Realtime gateway WS]
    WK[Worker pool<br/>execution + ingestion + reports]
    GW[LLM Gateway]
    MCP[REGIS MCP server]
    OB[Outbox relay]
    SCH[Scheduler / reaper]
  end
  subgraph Runtime_Plane[Runtime plane - private network]
    H1[Hermes container profile A]
    H2[Hermes container profile B]
  end
  subgraph Data
    PG[(PostgreSQL + pgvector)]
    RD[(Redis)]
    OBJ[(Object/Evidence store - local volume v1)]
  end
  EXT[(LLM providers)]
  UI-->PX-->API
  UI<-->PX<-->RT
  API-->PG
  WK-->PG
  WK-->H1
  WK-->H2
  H1-->GW
  H2-->GW
  H1-->MCP
  H2-->MCP
  MCP-->PG
  GW-->EXT
  OB-->PG
  OB-->RD
  RT-->RD
  SCH-->PG
  API-->OBJ
```

**Planes and trust boundaries**
| Boundary | Rule |
|---|---|
| Internet → Edge | Only 443 exposed. Edge terminates TLS, applies size/rate limits. |
| Edge → API/RT | Authenticated sessions only (except login/health). |
| App plane → Runtime plane | Only workers call Hermes (per-profile bearer key). Hermes is unreachable from browser/Internet. |
| Runtime plane → outside | Default-deny. Hermes may reach only GW and MCP. All provider egress happens from GW. Tool-driven web fetches go through an allowlisting egress proxy (SSRF control). |
| App plane → PostgreSQL | Application role without DDL/superuser; migrations use a separate role. |

## 3. Backend modules and dependency rules

Modules (Python packages under `backend/regis/modules/`):

| Module | Responsibility | May depend on |
|---|---|---|
| `iam` | users, orgs, memberships, roles, sessions, API keys, policy checks | `audit` (emit) |
| `projects` | projects, scopes, assets, repositories | `iam` |
| `agents` | agent definitions/versions, registry, validation | `iam`, `providers` (model refs), `skills` (tool refs) |
| `providers` | provider/model registry, credentials (encrypted), health, usage metadata | `iam` |
| `gateway` | LLM Gateway: normalization, streaming, refusal recording, rate limits, fallback policy | `providers`, `usage`, `audit` |
| `runtime` | RuntimeAdapter interface + Hermes adapter | `gateway` (config only), `events` |
| `orchestration` | tasks, plans, DAG, scheduling, leases, state machines, recovery | `agents`, `runtime`, `approvals`, `events`, `usage` |
| `approvals` | approval policies, requests, binding/invalidation | `iam`, `projects`, `audit` |
| `security_intel` | assessment workflows, analyzers, finding pipeline | `projects`, `orchestration`, `knowledge`, `findings` |
| `findings` | findings lifecycle, dedupe/correlation, evidence | `projects`, `knowledge` |
| `knowledge` | dictionary, concepts, relationships, sources, review workflow, graph queries | `iam` |
| `retrieval` | FTS, vector, hybrid retrieval, citations | `knowledge`, `memory` |
| `memory` | layered memory, provenance, retention | `iam`, `retrieval` |
| `skills` | skill registry, versions, tests, approval, compile-to-MCP | `iam`, `approvals` |
| `mcp_server` | exposes approved tools to Hermes; scope/approval/audit enforcement | `skills`, `projects`, `knowledge`, `memory`, `findings`, `approvals` |
| `diagnostics` | error classification, trace assembly, hypotheses | `events`, `orchestration` (read-only) |
| `reporting` | report templates and generation | `findings`, `projects` |
| `usage` | token/cost records, budgets | `providers` |
| `events` | event log, outbox, WS fan-out contracts | — |
| `audit` | append-only audit log | — |
| `notifications` | in-app/email notifications | `events` |

**Rules (enforced by an import-linter in CI):**
1. Dependencies form a DAG; `events` and `audit` are leaves.
2. A module's internals (`models`, `repo`) are private; other modules use its `service` interface or publish/consume domain events.
3. Cross-module transactions are allowed only in `orchestration` (the unit-of-work coordinator); other modules never open each other's transactions.
4. `api/` routes and `workers/` are thin: validate → call services → map errors.
5. No module imports a provider SDK except `gateway.adapters.*`.

## 4. Key runtime flows

### 4.1 Task execution (summary; detail in doc 11)
1. User creates a Task in a Project; Orchestrator builds an ExecutionPlan (DAG of ExecutionNodes) — optionally using a planner agent, always passed through human review if policy requires.
2. Plan approved → TaskRun created → ready nodes become `queued`.
3. Worker claims a node (lease), creates a NodeAttempt, checks budgets/limits, starts a Hermes run via the adapter with a deterministic idempotency key.
4. Hermes calls the LLM Gateway (model policy) and the REGIS MCP server (tools). Each MCP call is authorized against project scope, tool allowlist and approvals, and logged as a ToolInvocation.
5. Worker streams runtime events → normalized ExecutionEvents (outbox) → Redis → WS clients.
6. Output validated against the node's output schema; failures become typed errors. Verified results unlock dependent nodes; aggregation/verification nodes run per plan.

### 4.2 Approval-gated operation
Tool call → MCP server evaluates policy → if approval required: create `ApprovalRequest` bound to `operation_hash` (tool, canonicalized params, target, scope version, node attempt) → return `pending_approval` to the agent run → node attempt enters `waiting_approval` → human decides in UI → decision recorded → worker resumes (new run seeded from persisted state if the Hermes run was stopped). Parameter change ⇒ new hash ⇒ old approval void.

### 4.3 Knowledge ingestion
Source fetch (egress proxy) → raw snapshot stored → parser → candidate concepts (status `candidate`) → duplicate/conflict detection → review queue → human approve → `published` version → embeddings job → searchable. AI-generated drafts always enter as `candidate` with `origin=ai`.

## 5. Concurrency & scaling model
- API: stateless, N processes. Workers: N processes, each running up to `W` concurrent node attempts (async). Global and per-project caps in DB-backed counters checked at claim time.
- Hermes capacity: adapter reads `/v1/capabilities` and respects Hermes `max_concurrent_runs` (HTTP 429 → backoff, not failure).
- Scale-out: add worker and Hermes containers; PostgreSQL scaling via read replica for search/analytics first; Redis stays non-authoritative so it can be replaced or clustered.

## 6. Cross-cutting concerns
- **Identity of requests:** `request_id`, `org_id`, `project_id`, `actor`, `task_run_id`, `node_attempt_id` propagated via contextvars to logs, spans, events, audit.
- **Errors:** one error taxonomy (doc 18) shared by API, workers, diagnostics.
- **Config:** typed settings; secrets only via mounted files; separate configs per profile (doc 23).
- **Time:** UTC everywhere; `timestamptz`.
- **IDs:** UUIDv7 (time-ordered) for primary keys; human-friendly sequences for findings (`FND-0042`) per project.

## 7. Defensive-scope enforcement points (technical)
| Control | Where enforced |
|---|---|
| Scope allowlist/denylist | `projects.scope_service.check(operation)` called by MCP server and any worker tool |
| Read-only default | Tool descriptors carry `access: read|write|active`; `active` tools do not exist in v1 |
| No execution of analyzed code | No exec tools registered; Hermes toolsets exclude terminal/file-exec |
| Egress restriction | Network policy + proxy allowlist; GW is the only provider egress |
| Approval gates | MCP server + orchestrator state machine |
| Secret redaction | Central `redact()` on logs, events, tool outputs, evidence previews |
| Prompt-injection containment | Imported content wrapped as data with provenance tags; no content can alter policy tables; policy changes require authenticated human actions only (doc 20) |
