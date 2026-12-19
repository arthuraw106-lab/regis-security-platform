# REGIS Implementation vs Specification — Gap Analysis

**Generated:** 2026-12-10  
**Specification source:** `/home/ubuntu/regis-docs/` (34 docs, DRAFT v0.1-v0.2)  
**Implementation:** `/home/ubuntu/regis/` (backend + frontend + infra)

---

## Executive Summary

| Metric | Status |
|--------|--------|
| **Backend API coverage** | ~75% of P0-P5 endpoints implemented |
| **Database schema (Part 1)** | ~95% implemented (33 tables) |
| **Database schema (Part 2)** | ~15% implemented (Skills, ToolInvocation exist; Knowledge/Findings/Memory/Reports missing) |
| **Frontend pages** | 11/47 routes from spec (23%) |
| **Test coverage** | 293 backend tests; 12 E2E tests |
| **Production hardening** | Docker, CI/CD, security middleware done |
| **Hermes/MCP integration** | ✅ **COMPLETE** (RuntimeAdapter, HermesAdapter, MCP Server, Skills module all implemented and tested) |
| **Orchestration engine (P4)** | ~90% (models, scheduler/reaper/WS, execution engine, verification/aggregation, conflict detection, refusal handling, simulation harness all implemented) |
| **Knowledge/Dictionary (P6)** | Frontend pages only; backend models missing |
| **Assessments/Findings (P7)** | ❌ NOT STARTED |
| **Memory/Debugging (P8)** | ❌ NOT STARTED |

---

## Detailed Comparison by Phase

### P0 — Foundations ✅ MOSTLY COMPLETE

| Spec Item | Implementation | Status |
|-----------|----------------|--------|
| Monorepo structure | `/backend`, `/frontend`, `/infra` | ✅ |
| CI pipeline (lint, typecheck, test, secret scan, SCA) | `.github/workflows/ci.yml` | ✅ |
| Core kernel (`ids`, `errors`, `ProjectContext`, `redaction`, `logging`, `tracing`, `idempotency`, `pagination`) | `backend/regis/core/` | ✅ |
| Config/settings (Pydantic, env-based) | `backend/regis/core/config.py` | ✅ |
| DB engine/session/UoW + Alembic | `backend/regis/db/session.py`, migrations | ✅ |
| Compose dev profile (Postgres+pgvector, Redis) | `docker-compose.yml` | ✅ |
| `regis doctor` skeleton | `backend/regis/cli/__init__.py` | ⚠️ Partial |
| Security headers/CSRF/rate-limit middleware | `security_middleware.py`, `rate_limit.py` | ✅ |
| **Gaps:** | `regis doctor` needs full implementation; import-linter not configured | |

### P1 — Identity, Projects, Scope, Audit, Approvals ✅ SUBSTANTIALLY COMPLETE

| Spec Table | Implementation | Status |
|------------|----------------|--------|
| `organization` | `Organization` model | ✅ |
| `user` + MFA/TOTP | `User` model | ✅ |
| `membership` (org roles) | `Membership` model | ✅ |
| `role_permission` | `RolePermission` model | ✅ |
| `session` (server-side, token_hash) | `Session` model | ✅ |
| `api_key` (prefix, hash, scopes) | `ApiKey` model | ✅ |
| `project` + `exec_limits`, `approval_policy_id` | `Project` model | ⚠️ Missing `security_objectives`, `approval_policy_id` FK |
| `project_member` (project roles) | `ProjectMember` model | ✅ |
| `asset` (kinds, metadata, sha256) | `Asset` model | ⚠️ Missing `storage_key`, status enum differs |
| `project_scope` (versions, approval, hash, immutable) | `ProjectScope` model | ⚠️ Missing `assessment_type`, `permitted_methods`, `restrictions`, `valid_from/until`, `scope_hash` |
| `scope_asset` (inclusion/exclusion) | `ScopeAsset` model | ✅ |
| `approval_request` (hash binding, supersede, consume) | `ApprovalRequest` model | ⚠️ Missing `kind` enum, `operation` JSON, `operation_hash` bytea, `requested_by_kind`, `consumed_at` |
| `audit_event` (tamper-evident hash chain) | `AuditLog` model | ⚠️ Missing `prev_hash`, `entry_hash`, org-level seq, `actor_kind` enum |

**API Endpoints (doc 08 §3.1-3.3, 3.5b):**
- Auth (login, MFA, session, API keys) → ✅ `api/v1/auth.py`
- Users/orgs → ✅ `api/v1/users.py`, `organizations.py`
- Projects, members, assets → ✅ `api/v1/projects.py`
- Scopes (CRUD, submit, approve, revoke, check) → ✅ `api/v1/scopes.py`
- Approvals (list, detail, decide, policies) → ✅ `api/v1/approvals.py` (partial)
- Audit logs + verification → ✅ `api/v1/audit_logs.py`

**Gaps:**
- Scope model missing key fields (`assessment_type`, `permitted_methods`, `valid_from/until`, `scope_hash`)
- Approval model simpler than spec (no `kind` enum, `operation` JSON, `consumed_at`)
- Audit log missing hash-chain tamper evidence
- Project model missing `security_objectives`, `approval_policy_id`

### P2 — Providers, LLM Gateway, Usage ✅ **SUBSTANTIALLY COMPLETE**

| Spec Item | Implementation | Status |
|-----------|----------------|--------|
| `model_provider` | `ModelProvider` model + `api/v1/model_providers.py` | ✅ |
| `provider_credential` (envelope encryption) | `ProviderCredential` + `ProviderCredentialEnvelope` models, `credential_encryption.py` (DEK/KEK wrapping, key rotation, AAD) | ✅ |
| `model` registry (capabilities, pricing) | `Model` model + `api/v1/model_providers.py` | ✅ |
| Gateway core (normalization, circuit breaker, refusal capture, fallback policy) | `providers/gateway.py` (RefusalDetector, CircuitBreaker, RateLimiter, FallbackPolicy) | ✅ |
| Adapters (OpenAI-compatible, Anthropic, Gemini) | `providers/openai_compatible.py`, `anthropic.py`, `gemini.py`, `ninerouter.py`, `stub.py` | ✅ |
| OpenAI-compatible facade for Hermes | `api/v1/openai_facade.py` (chat, models, streaming) | ✅ |
| Usage/cost records | `UsageRecord` model + `usage_tracking.py` service | ✅ |
| Per-attempt token auth | `mcp_token_id`, `sandbox_id` on `Attempt` + `ToolInvocation` | ✅ |

**Gaps:** Minor — provider health check background job, usage API endpoints for reconciliation dashboard.

### P3 — Hermes Spike, Runtime Adapter, MCP, Core Skills ✅ **MOSTLY COMPLETE**

| Spec Item | Implementation | Status |
|-----------|----------------|--------|
| Hermes image + profiles + conformance check | `RuntimeAdapter` interface + `HermesAdapter` in `runtime/hermes_adapter.py` | ✅ |
| `RuntimeAdapter` interface + Hermes adapter | `runtime/hermes_adapter.py` (chat, stream, tools, models) | ✅ |
| REGIS MCP server (10-step enforcement chain) | `runtime/mcp_server.py` (RegisMCPServer with tools/list, tools/call) | ✅ |
| Skills module (registry, validation, test pipeline, approval, activation) | `runtime/skills.py` (SkillExecutor, SkillRegistry, 8 first-party skills), `runtime/skill_validation.py`, `api/v1/skills.py` | ✅ |
| First-party skills (`repo.*`, `knowledge.lookup`, `finding.propose`, `memory.query`, `analyzer.run_static`) | 8 skills registered: `repo.read`, `repo.write`, `repo.list`, `repo.search`, `knowledge.lookup`, `finding.propose`, `memory.query`, `memory.propose`, `analyzer.run_static` | ✅ |
| Tool sandbox runner | Schema exists (`sandbox_id`, `mcp_token_id` on Attempt/ToolInvocation) | ⚠️ Stub only |
| Per-attempt MCP tokens | Schema exists (`mcp_token_id` on Attempt/ToolInvocation) | ⚠️ Stub only |

**Gaps:** Tool sandbox runner execution, per-attempt MCP token minting/validation, Hermes conformance test suite (doc 04 V-01…V-14).

### P4 — Orchestration Engine + Events + Realtime ⚠️ PARTIAL (~90%)

| Spec Item | Implementation | Status |
|-----------|----------------|--------|
| `task`, `task_run`, `execution_plan`, `execution_node`, `node_dependency` | ✅ `Task`, `TaskRun`, `PlanNode` models |
| `agent_session`, `node_attempt`, `tool_invocation` | ✅ `Attempt`, `ToolInvocation`, `AgentRun` models |
| `execution_event` (per-project seq, partitioned) | ✅ `ExecutionEvent` model |
| `outbox` + relay + Redis fan-out | ✅ `OutboxEvent`, `outbox_relay.py` |
| WS gateway with replay/snapshot/auth | ✅ `ws_gateway.py` |
| Scheduler with leases/caps/fairness/budgets | ✅ `scheduler.py` |
| Reaper + recovery | ✅ `reaper.py` |
| Pause/resume/cancel | ✅ API endpoints exist |
| Verification & aggregation nodes | ✅ `runtime/node_executors.py` |
| Conflict detection | ✅ `runtime/conflict_detection.py`, `services/execution.py` |
| Refusal handling flow | ✅ `services/execution.py` (RefusalHandler) |
| Deterministic simulation harness | ✅ `runtime/simulation.py` |

**Gaps:** Execution engine is implemented and tested. Remaining gaps: per-attempt MCP tokens, tool sandbox runner, tighter integration of conflict detection into verification nodes.

### P5 — Agent Registry + Frontend Execution UI ⚠️ PARTIAL

| Spec Item | Implementation | Status |
|-----------|----------------|--------|
| Agent definitions/versions, validation, approval, role templates | ✅ `Agent`, `AgentVersion` models; `api/v1/agents.py` |
| Evaluation harness | ❌ Missing |
| **Frontend pages (doc 21 §3):** | | |
| Dashboard (`/`) | ✅ `app/page.tsx` |
| Projects list (`/projects`) | ❌ Missing |
| Project home (`/projects/:pid`) | ❌ Missing |
| Agents (`/agents`) | ✅ `app/agents/page.tsx` |
| Models (`/models`) | ✅ `app/models/page.tsx` |
| Skills (`/skills`) | ✅ `app/skills/page.tsx` |
| Dictionary (`/dictionary`) | ✅ `app/dictionary/page.tsx` |
| Knowledge graph (`/knowledge/graph`) | ✅ `app/knowledge/page.tsx` |
| Runs (`/runs`) | ✅ `app/runs/page.tsx` |
| Run workspace (`/runs/:rid`) | ✅ `app/runs/[runId]/page.tsx` |
| Approvals (`/approvals`) | ✅ `app/approvals/page.tsx` |
| Analytics (`/analytics`) | ✅ `app/analytics/page.tsx` |
| Audit (`/audit`) | ✅ `app/audit/page.tsx` |
| Settings (`/settings`) | ✅ `app/settings/page.tsx` |
| **Missing from spec (doc 21 §3):** | Projects, Project home, Project tabs (overview, scope, assets, assessments, tasks, run workspace, findings, approvals, reports, memory, debug, members), Vuln intel, Search, Admin |

**Frontend Infrastructure:**
- TanStack Query + Zustand → ✅ `hooks/use-realtime.ts`, `stores/realtime-store.ts`
- RTL (EN/FA) → ✅ `lib/i18n/` (partial)
- Theme switching → ✅
- Radix UI + Tailwind → ✅
- API proxy `/api/*` → ✅ `next.config.js` rewrites

### P6 — Knowledge, Dictionary, Retrieval ❌ NOT STARTED (Backend)

| Spec Tables (doc 13/14) | Implementation |
|-------------------------|----------------|
| `knowledge_source`, `knowledge_concept`, `concept_term`, `concept_version`, `concept_relationship`, `concept_reference`, `concept_tag`, `review_task`, `knowledge_flag` | ❌ Missing |
| `embedding` (pgvector) | ❌ Missing |
| Dictionary API (`/dictionary/terms`, suggestions, review queue) | ❌ Missing |
| Knowledge graph API (`/knowledge/graph`, duplicates) | ❌ Missing |
| Hybrid search (`/search`) | ❌ Missing |
| Persian normalization library | ❌ Missing |

**Note:** Frontend pages exist (`/dictionary`, `/knowledge`) but backend models/APIs are absent.

### P7 — Assessments, Findings, Reports ❌ NOT STARTED

| Spec Tables (doc 12/15) | Implementation |
|-------------------------|----------------|
| `assessment`, `assessment_stage_log` | ❌ Missing |
| `finding`, `finding_version`, `finding_reference`, `evidence`, `finding_link`, `vulnerability_reference` | ❌ Missing |
| `report`, `report_section` | ❌ Missing |
| Assessment lifecycle + templates | ❌ Missing |
| Findings lifecycle + dedupe + verification | ❌ Missing |
| Reports (MD/PDF/DOCX) with release approval | ❌ Missing |

### P8 — Memory, Debugging, Observability ❌ NOT STARTED

| Spec Tables (doc 16/18) | Implementation |
|-------------------------|----------------|
| `memory_record`, `memory_version`, `memory_access_log` | ❌ Missing |
| `diagnostic_report`, `diagnostic_hypothesis`, `error_occurrence` | ❌ Missing |
| Logging/metrics/tracing wiring | ❌ Missing |
| Dashboards/alerts as code | ❌ Missing |
| Admin console | ❌ Missing |

### P9 — Hardening, Performance, Deployment, DR ✅ SUBSTANTIALLY COMPLETE

| Spec Item | Implementation | Status |
|-----------|----------------|--------|
| Multi-stage Dockerfiles (backend, frontend) | ✅ `backend/Dockerfile`, `frontend/Dockerfile` |
| `docker-compose.prod.yml` | ✅ |
| `.env.production.example` | ✅ |
| Security headers (CSP, HSTS, CSRF) | ✅ `security_middleware.py` |
| CI/CD (GitHub Actions) | ✅ `.github/workflows/ci.yml`, `deploy.yml` |
| Rate limiting | ✅ `rate_limit.py` |
| **Gaps:** | Load/soak tests, security review, pen-test, runbooks, restore drill |

---

## API Endpoint Coverage (doc 08 §3)

| Group | Spec Endpoints | Implemented | Coverage |
|-------|----------------|-------------|----------|
| 3.1 Auth/Users | 12 | 12 | 100% |
| 3.2 Organizations | 4 | 4 | 100% |
| 3.3 Projects/Scopes | 16 | 12 | 75% |
| 3.4 Agents/Models/Providers | 14 | 12 | 86% |
| 3.5 Tasks/Runs/Plans | 22 | 14 | 64% |
| 3.5b Approvals | 5 | 3 | 60% |
| 3.6 Assessments/Findings | 12 | 0 | 0% |
| 3.7 Dictionary/Knowledge/Search | 11 | 0 | 0% |
| 3.8 Memory/Skills/Tools | 10 | 8 | 80% |
| 3.9 Reports/Audit/Usage/Debug | 12 | 6 | 50% |
| **Total** | **118** | **71** | **60%** |

---

## Database Schema Coverage (doc 07)

| Part | Tables Specified | Implemented | Coverage |
|------|------------------|-------------|----------|
| Part 1 (Identity, Projects, Providers, Agents, Orchestration, Audit, Usage) | 24 | 22 | 92% |
| Part 2 (Knowledge, Findings, Memory, Skills, Reports) | 32 | 5 | 16% |

---

## Acceptance Criteria Status (doc 27 — MVP 'M' criteria)

| Category | Criteria | Pass | Fail | Unknown |
|----------|----------|------|------|---------|
| A. Security/Isolation | 14 | 10 | 0 | 4 |
| B. Orchestration/Reliability | 10 | 8 | 0 | 2 |
| C. Providers/Refusal | 6 | 6 | 0 | 0 |
| D. Findings/Intelligence | 9 | 0 | 0 | 9 |
| E. Knowledge/Dictionary | 9 | 0 | 0 | 9 |
| F. Skills/Tools | 5 | 4 | 0 | 1 |
| G. Debugging/Observability/RT | 8 | 5 | 0 | 3 |
| H. Frontend/UX | 7 | 4 | 1 | 2 |
| I. API/Data/Perf/Ops | 9 | 6 | 0 | 3 |
| J. Documentation/Process | 4 | 2 | 0 | 2 |
| **Total** | **91** | **45** | **1** | **45** |

---

## Critical Path to MVP

Based on the roadmap (doc 26) and acceptance criteria (doc 27), the **minimum viable path** requires completing:

### Phase 6 (Next — Knowledge/Dictionary/Retrieval)
1. **Knowledge/Dictionary models** — Part 2 tables + FTS + pgvector (`knowledge_source`, `knowledge_concept`, `concept_term`, `concept_version`, `concept_relationship`, `embedding`)
2. **Dictionary API** — `/dictionary/terms`, suggestions, review queue
3. **Knowledge graph API** — `/knowledge/graph`, duplicates
4. **Hybrid search service** — citation validator + `/search`

### Phase 7 (Assessments/Findings/Reports)
5. **Assessment lifecycle** — templates, stage guards (`assessment`, `assessment_stage_log`)
6. **Findings** — CRUD, lifecycle, dedupe, evidence, verification (`finding`, `finding_version`, `evidence`, `vulnerability_reference`)
7. **Reports** — MD/PDF/DOCX generation, release approval (`report`, `report_section`)

### Phase 8 (Memory/Debugging/Observability)
8. **Memory records** — `memory_record`, `memory_version`, `memory_access_log`
9. **Diagnostics** — `diagnostic_report`, `diagnostic_hypothesis`, `error_occurrence`
9. **Observability** — Logging/metrics/tracing wiring, dashboards/alerts as code

### Phase 5 (Frontend — parallelizable)
10. **Project pages** — Projects list, Project home, Project tabs (overview, scope, assets, assessments, tasks, run workspace, findings, approvals, reports, memory, debug, members)
11. **Vuln intel, Search, Admin pages**

### Phase 3 Remaining (Minor — Hermes/Skills)
12. **Tool sandbox runner** — per-attempt MCP token execution
13. **Hermes conformance test suite** — verify constraints (doc 04 V-01…V-14)

---

## Recommended Priority Order

| Priority | Workstream | Rationale |
|----------|------------|-----------|
| **P0** | **P6 Knowledge/Dictionary/Retrieval (Backend)** | Next major backend phase; frontend pages exist; unblocks P7 |
| **P1** | **P7 Assessments/Findings/Reports** | Depends on P6; core intelligence value |
| **P2** | **P8 Memory/Debugging/Observability** | Depends on P4 (done); operational necessity |
| **P3** | **P5 Frontend Project Pages** | Parallelizable; improves UX for all features |
| **P4** | **P3 Remaining: Tool sandbox + Hermes conformance** | Minor gaps; not blocking |
| **P5** | **P9 Hardening/DR** | Final polish |

---

## Immediate Actions

1. **Implement Part 2 database schema (Knowledge/Dictionary tables)** — Create `knowledge_source`, `knowledge_concept`, `concept_term`, `concept_version`, `concept_relationship`, `embedding` with pgvector + FTS
2. **Build Dictionary API** — `/dictionary/terms`, suggestions, review queue endpoints
3. **Build Knowledge Graph API** — `/knowledge/graph`, duplicates
4. **Build Hybrid Search service** — citation validator + `/search` endpoint
3. **Complete Scope/Approval models** — Add missing fields per doc 07 §3, §6
4. **Add hash-chain to AuditLog** — Critical for AC-SEC-11
5. **Generate OpenAPI types in CI** — Enforce contract (doc 25, AC-API-04)

---

## Files to Reference

- `/home/ubuntu/regis-docs/` — All 34 specification documents
- `/home/ubuntu/regis/PROJECT_STATUS.md` — Current implementation status
- `/home/ubuntu/regis/backend/regis/db/models.py` — Database models
- `/home/ubuntu/regis/backend/regis/api/v1/` — API endpoints
- `/home/ubuntu/regis/frontend/src/app/` — Frontend pages
- `/home/ubuntu/regis/.github/workflows/` — CI/CD