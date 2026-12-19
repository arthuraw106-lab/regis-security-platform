# 26 — Implementation Roadmap

**Status:** DRAFT v0.1. Dependency-aware phases for a single-VPS initial deployment with a future scale path. Effort is expressed in relative size (S/M/L/XL), **not calendar time**; calendar estimates require team size and velocity (open question Q-04/Q-10). Each phase ends with exit criteria that are verified by *executed* tests recorded in the progress ledger (doc 30).

## Phase map
```mermaid
flowchart LR
  P0[P0 Foundations] --> P1[P1 Identity, projects, scope, audit, approvals]
  P1 --> P2[P2 Providers + LLM Gateway + usage]
  P1 --> P3[P3 Hermes spike + adapter + MCP + core skills]
  P2 --> P3
  P3 --> P4[P4 Orchestration + events + realtime]
  P4 --> P5[P5 Agents registry + frontend execution UI]
  P1 --> P6[P6 Knowledge + dictionary + retrieval]
  P5 --> P7[P7 Assessments + findings + reports]
  P6 --> P7
  P4 --> P8[P8 Memory + debugging + observability]
  P7 --> P9[P9 Hardening + perf + deployment + DR = MVP release]
  P8 --> P9
  P9 --> V1[V1 phases]
  V1 --> V2[V2 phases]
```

## P0 — Foundations (size M)
- **Objective:** repo, tooling, CI, kernel, DB baseline.
- **Deps:** none. **Pins:** decide ADR-0002 version pins (doc 05 verification debt) and ADR-0001 Hermes pin (V-01).
- **Tasks:** create monorepo per doc 06; `Makefile`; CI pipeline (lint, type-check, unit, import-linter, secret scan, SCA); `backend/regis/core` (ids UUIDv7, errors, ProjectContext, redaction, logging, tracing, idempotency, pagination); config/settings; DB engine/session/UoW; Alembic baseline; Compose dev profile (postgres+pgvector, redis); `regis doctor` skeleton; docs copied to `docs/architecture/`; ledger initialized.
- **Files/modules:** `backend/regis/{core,config,db}`, `infra/compose/dev.yml`, CI config.
- **DB:** extensions, roles (app/migrator/readonly), `audit_event` + hash-chain function, `project_event_seq`.
- **API:** `/health/live`, `/health/ready`. **Frontend:** Next.js shell, tokens, i18n scaffolding, auth page stub.
- **Tests:** unit for core utilities; migration upgrade/downgrade; redaction tests; import-linter active.
- **Security checks:** secret scanning in CI; no default creds; DB grants test (app role cannot UPDATE/DELETE audit).
- **Exit:** CI green from clean clone; `make dev` works; ledger shows P0 complete with test artifacts.

## P1 — Identity, projects, scope, audit, approvals base (size L)
- **Objective:** secure multi-user foundation with scope and approval engines (no agents yet).
- **Deps:** P0.
- **Tasks:** iam (users, orgs, memberships, sessions, MFA, API keys, policy engine, role seeds); projects (members, assets, uploads with safe extraction/validation, snapshots); scope versioning/approval/expiry/check service; approvals engine (requests, hash binding, supersede, consume, policies, expiry); audit module + verification job; notifications (in-app); security headers/CSRF/rate-limit middleware.
- **DB:** tables doc 07 §2–3, approvals, audit.
- **API:** auth, users, orgs, projects, assets, scopes, approvals (doc 08 §3.1–3.3, 3.5b, audit).
- **Frontend:** login/MFA, project list/home, members, assets, scope UI, approval center (shell).
- **Tests:** T-AUTH-*, T-AUTHZ matrix, T-ISO (API + SQL), T-SCOPE, T-APPR (unit/integration), upload/zip-bomb, CSRF, rate limit, audit chain tamper test.
- **Security checks:** Argon2 params, lockout, session rotation, safe extraction.
- **Exit:** isolation and authz suites green; scope/approval semantics demonstrated by API-level tests; audit verification passes.

## P2 — Providers, LLM Gateway, usage (size L)
- **Deps:** P1 (iam, audit). **Verification first:** VP-01…VP-03 documented in `docs/providers/`.
- **Tasks:** provider/model registry; credential envelope encryption + master key handling; Gateway core (normalization, timeouts, retries, rate limits, streaming, circuit breaker, refusal capture, fallback policy); adapters: `openai_compatible`, one native provider (e.g., Anthropic), then OpenAI, Gemini (V1 if time); usage/cost records; per-attempt token auth; OpenAI-compatible facade for Hermes; stub provider server for tests.
- **DB:** providers, credentials, models, usage.
- **API:** doc 08 §3.4 (+ gateway internal).
- **Frontend:** provider/model manager (basic), usage view.
- **Tests:** adapter contract suites (stub + gated live smoke), T-REF-*, fallback policy tests, secret redaction, rate-limit/backoff, streaming, usage accounting.
- **Exit:** refusal never leads to cross-provider retry without approval (test evidence); secrets absent from all outputs (scan); stub + ≥ 1 live adapter verified.

## P3 — Hermes spike, runtime adapter, MCP server, core skills (size XL)
- **Deps:** P1, P2. **Spike (time-boxed, produces ADR-0001):** execute verification items V-01…V-14 (doc 04 §7) in a clean container; update doc 04 with results; decide profiles/toolset restrictions, memory/skill/fallback disabling, base_url→Gateway behavior, per-run workspace findings.
- **Tasks:** Hermes image + profiles + conformance check; `RuntimeAdapter` interface + Hermes adapter (start/stream/status/cancel/approval/resolve-unknown/capabilities/health) with contract tests; REGIS MCP server with the 10-step enforcement chain; skills module (registry, validation, tests pipeline, approval, activation) + first-party skills (`repo.*`, `knowledge.lookup` stub, `finding.propose`, `memory.query/propose` stubs, `analyzer.run_static` stub); tool sandbox runner; per-attempt MCP tokens.
- **DB:** skills tables, tool_invocation.
- **API:** skills/tools endpoints; internal MCP.
- **Tests:** adapter contract vs pinned Hermes; stub-gateway scenarios (refusal, 5xx, fallback mismatch); T-PI-* with compliant-attacker stub model; skill gates; sandbox escape tests; MCP enforcement tests (scope/approval/hash).
- **Security checks:** Hermes network isolation test; forbidden toolset conformance failure blocks scheduling.
- **Exit:** a scripted agent run executes through Hermes→Gateway→MCP with all enforcement tests green; limitations documented; if Hermes cannot meet a constraint (e.g., memory disable), documented fallback implemented (doc 16 §6).

## P4 — Orchestration engine + events + realtime (size XL)
- **Deps:** P3.
- **Tasks:** task/task_run/plan/node/attempt entities and state machines; planner interface (template-based first, LLM planner next); scheduler with leases/caps/fairness/budgets; reaper + recovery; outbox + relay + Redis fan-out; WS gateway with replay/snapshot/authorization; pause/resume/cancel; verification & aggregation nodes; conflict detection; refusal handling flow; deterministic simulation harness.
- **DB:** execution tables, events, outbox, counters.
- **API:** doc 08 §3.5 and WS.
- **Tests:** invariants I1–I6 under random DAG/fault schedules; recovery suite; duplicate events; cancellation; partial failure; realtime convergence/auth fuzz.
- **Exit:** exactly-once-effect demonstrated under fault injection; 100-node DAG with caps respected; client convergence test passes.

## P5 — Agent registry + frontend execution UI (size L)
- **Deps:** P4.
- **Tasks:** agent definitions/versions, validation, approval, role templates; evaluation harness skeleton; frontend: agents, run workspace (workflow visualizer), agent monitor, approval center full, node detail, model manager, task creation; realtime client and reducers.
- **Tests:** frontend suites (a11y, RTL, reducers, reconnect), E2E (login→scope→run→approval), XSS corpus.
- **Exit:** user can configure N agents, run, watch live, pause/resume/cancel, approve gates.

## P6 — Knowledge, dictionary, retrieval (size XL, parallelizable with P4/P5 after P1)
- **Deps:** P1, P2 (embeddings via Gateway).
- **Tasks:** knowledge tables (doc 13/14), normalization library (Persian), CRUD/versioning, review workflow, import pipeline (CWE first), duplicate detection (basic), embeddings jobs, hybrid retrieval service, citation validator, dictionary UI (search/term/review), graph relations (API), `knowledge.lookup` skill wired.
- **Tests:** normalization, versioning, attribution rules, license rule (no full text), retrieval eval sets (EN/FA), leakage = 0, exact-id 100%.
- **Exit:** Persian/English lookup meets calibrated targets on labeled set; AI drafts cannot bypass review.

## P7 — Assessments, findings, reports (size XL)
- **Deps:** P5, P6.
- **Tasks:** assessment lifecycle + templates (code review first); asset normalizer; analyzer plug-in contract + first analyzer(s) (R-12-01 decision); findings tables/lifecycle/dedupe; verification nodes; evidence store + redaction; reports (MD/PDF) with release approval; reviewer workflow UI.
- **Tests:** doc 12 §9, doc 15 §9 criteria; seeded-vulnerability eval dataset; sentinel no-execution test; stage-skipping tests.
- **Exit:** end-to-end UC-1 on a seeded lab repository with documented precision/recall and zero fabricated references.

## P8 — Memory, debugging, observability (size L)
- **Deps:** P4 (parallel with P6/P7).
- **Tasks:** memory module (doc 16); diagnostics engine (rules, reports, DB constraint); logging/metrics/tracing wiring; dashboards/alerts as code; admin console; error aggregation.
- **Tests:** memory suites; fault-injection → diagnosis mapping; metric cardinality; alert firing in staging.
- **Exit:** operators diagnose injected faults using dashboards/console only.

## P9 — Hardening, performance, deployment, DR → **MVP release** (size L)
- **Deps:** P7, P8.
- **Tasks:** P2 deployment profile complete (Caddy, networks, secrets, backups, restore drill); load/soak tests and calibration of caps and thresholds; security review (threat model walk-through, SAST/SCA/image scans, pen-test-style checks **against REGIS in a lab only**); documentation reconciliation (cross-doc consistency audit); acceptance checklist execution (doc 27); runbooks.
- **Exit:** doc 27 MVP criteria all demonstrably passed with run artifacts; known limitations documented; release artifacts (images, SBOM, migrations) produced.

## V1 phases (outline)
V1-A config review + SCA/SBOM + advisory re-evaluation; V1-B threat modeling workflow + architecture/doc analysis; V1-C knowledge graph explorer + full ingestion + dup/conflict/outdated detection; V1-D model comparison + Gemini + eval gating + LLM explainer; V1-E CVSS/risk matrix, remediation/SLA, DOCX; V1-F OIDC, third-party skill import with signing, full dashboards/alerts.

## V2 phases (outline)
V2-A lab simulation harness (isolated, allowlisted, approval-bound); V2-B multi-org hardening (RLS mandatory, tenant quotas); V2-C P3 scale-out profile + workflow-engine evaluation; V2-D advanced analytics/posture benchmarking.

## Cross-phase rules
- A phase is "done" only when its tests ran and passed (artifacts), docs updated, ledger updated; unfinished items remain listed.
- Early risk retirement: P3 spike before building on Hermes assumptions; P2 verification before adapters.
- Feature flags for incomplete UI; no placeholder endpoints in release builds.
- Each migration is expand/contract-safe from P1 onward.
