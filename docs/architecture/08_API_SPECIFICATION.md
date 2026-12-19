# 08 — API Specification (v1)

**Status:** DRAFT v0.1 — covers all groups required by the brief for the entities defined in 07 Part 1. Knowledge/dictionary, findings, memory, skills and reports endpoints are listed with full method/URL/authz/idempotency but their **request/response field schemas are completed after docs 13–17** (marked ◐). OpenAPI 3.1 is generated from Pydantic models; this document is the contract the models must satisfy.

## 1. Conventions
- **Base:** `/api/v1`. JSON (`application/json`), UTF-8, camelCase in JSON, snake_case in DB.
- **AuthN:** session cookie (`HttpOnly; Secure; SameSite=Lax`) for browser; `Authorization: Bearer <api_key>` for automation. Browser state-changing requests require CSRF token header `X-CSRF-Token` (double-submit bound to session).
- **AuthZ:** each endpoint names the required permission (07 `role_permission`) **and** project membership where project-scoped. Missing/foreign project → `404` (not `403`) to avoid existence leaks.
- **IDs:** UUIDv7 strings. **Time:** RFC 3339 UTC.
- **Pagination:** cursor-based: `?limit=50&cursor=<opaque>` (max 200) → `{items, nextCursor}`. **Filtering:** explicit whitelisted query params; **sorting:** `sort=field,-field` whitelisted.
- **Idempotency:** all `POST` that create resources or trigger actions accept `Idempotency-Key` (≤255 chars); stored 24 h scoped to (principal, route); same key + different body → `409 idempotency_conflict`; same key + same body → original response replayed with `Idempotent-Replay: true`.
- **Concurrency control:** mutable resources return `ETag`; `PATCH/PUT` require `If-Match` → `412` on mismatch.
- **Rate limiting:** per principal and per IP at edge + app (Redis token bucket). Response headers `RateLimit-Limit/Remaining/Reset`; `429` with `Retry-After`. Defaults: auth endpoints 10/min/IP; normal 600/min/principal; heavy (search, report) 60/min; run-start 30/min/project (configurable).
- **Errors:** RFC 9457 problem details:
```json
{"type":"https://regis.local/errors/scope_violation","title":"Operation outside approved scope",
 "status":403,"code":"scope_violation","detail":"asset X is excluded in scope v3",
 "requestId":"…","errors":[{"field":"assetId","message":"excluded"}]}
```
Stable `code` values: `unauthenticated, forbidden, not_found, validation_failed, conflict, idempotency_conflict, precondition_failed, rate_limited, scope_violation, approval_required, budget_exhausted, state_conflict, provider_error, internal_error`.
- **Secrets:** never returned. Provider credentials are write-only; responses show `last4`.
- **Validation:** Pydantic strict mode, unknown fields rejected (`422`), size limits (body 1 MB default; uploads separate).

## 2. Common schemas (excerpt)
```jsonc
// Project
{"id":"uuid","orgId":"uuid","name":"string(1..120)","slug":"[a-z0-9-]{3,60}","description":"string?","ownerId":"uuid",
 "securityObjectives":[{"key":"string","text":"string"}],"status":"active|archived",
 "execLimits":{"maxParallelNodes":5,"monthlyBudgetUsd":50},"approvalPolicyId":"uuid","etag":"string"}
// Task
{"id":"uuid","projectId":"uuid","title":"string","description":"string","kind":"string",
 "inputs":{},"constraints":{},"priority":0-100,"requestedAgents":"int?","executionMode":"auto|sequential|parallel|dag|hybrid"}
// TaskRun (state per doc 11 §2.1)
{"id":"uuid","taskId":"uuid","runNo":1,"state":"running","scopeId":"uuid","budget":{},"limits":{},
 "currentPlanId":"uuid","startedAt":"…","endedAt":null,"finalResultId":null,"error":null}
// ApprovalRequest
{"id":"uuid","kind":"tool_operation","state":"pending","operation":{"tool":"…","params":{},"target":"…","scopeHash":"…"},
 "operationHash":"hex","requestedBy":{"kind":"agent","id":"…"},"expiresAt":"…"}
```

## 3. Endpoints

Legend: **P** = required permission; **Idem** = honors Idempotency-Key; **Pg** = paginated.

### 3.1 Authentication and users
| Method | URL | Purpose | P | Notes |
|---|---|---|---|---|
| POST | /auth/login | Email+password → session (+MFA challenge) | public | rate-limited, lockout after 5 fails (progressive), generic error |
| POST | /auth/mfa/verify | Complete TOTP | session-pending | |
| POST | /auth/logout | Destroy session | session | |
| GET | /auth/session | Current principal, memberships, permissions, CSRF token | session | |
| POST | /auth/password/change | Change password | session | requires current password; invalidates other sessions |
| POST | /auth/api-keys | Create API key (shown once) | `apikey.manage` | Idem |
| GET | /auth/api-keys | List (prefix, scopes, last used) | `apikey.manage` | Pg |
| DELETE | /auth/api-keys/{id} | Revoke | `apikey.manage` | |
| GET | /users | List org users | `user.read` | Pg, filter `role,status,q` |
| POST | /users | Invite/create user | `user.manage` | Idem |
| PATCH | /users/{id} | Update profile/role/status | `user.manage` | If-Match |

### 3.2 Organizations
| Method | URL | Purpose | P |
|---|---|---|---|
| GET | /orgs/current | Org details/settings | `org.read` |
| PATCH | /orgs/current | Update settings | `org.manage` |
| GET | /orgs/current/members | Members+roles | `org.read` |
| PUT | /orgs/current/members/{userId} | Set role | `org.manage` |

### 3.3 Projects and scopes
| Method | URL | Purpose | P |
|---|---|---|---|
| GET | /projects | List accessible projects (Pg; filter `status,q`) | `project.read` |
| POST | /projects | Create (Idem) | `project.create` |
| GET | /projects/{pid} | Detail | member |
| PATCH | /projects/{pid} | Update (If-Match) | `project.manage` |
| POST | /projects/{pid}/archive | Archive | `project.manage` |
| GET/PUT/DELETE | /projects/{pid}/members[/{uid}] | Membership | `project.manage` |
| GET/POST | /projects/{pid}/assets | List/register asset (Idem) | `asset.manage` |
| POST | /projects/{pid}/assets/uploads | Start upload (size/type validated; returns upload URL/ID) | `asset.manage` |
| GET/DELETE | /projects/{pid}/assets/{aid} | Detail/remove | `asset.manage` |
| GET | /projects/{pid}/scopes | Scope versions | member |
| POST | /projects/{pid}/scopes | Create new draft scope version | `scope.manage` |
| POST | /projects/{pid}/scopes/{sid}/submit | Submit for approval | `scope.manage` |
| POST | /projects/{pid}/scopes/{sid}/approve | Approve (owner/lead, not the author if policy says four-eyes) | `scope.approve` |
| POST | /projects/{pid}/scopes/{sid}/revoke | Revoke (cancels dependent pending approvals; running runs move to `pausing`) | `scope.approve` |
| POST | /projects/{pid}/scopes/{sid}/check | Dry-run: would operation X be in scope? Body `{operation}` → `{allowed, reasons[]}` | member |

### 3.4 Agents, models, providers
| Method | URL | Purpose | P |
|---|---|---|---|
| GET/POST | /agents | List/create agent definition | `agent.read` / `agent.manage` |
| GET | /agents/{id} | Definition + versions | `agent.read` |
| POST | /agents/{id}/versions | Create draft version | `agent.manage` |
| POST | /agents/{id}/versions/{v}/validate | Static validation (schemas, tools exist, model capabilities) | `agent.manage` |
| POST | /agents/{id}/versions/{v}/approve | Approve (immutable afterwards) | `agent.approve` |
| POST | /agents/{id}/versions/{v}/retire | Retire | `agent.manage` |
| GET | /providers | List providers (no secrets) | `provider.read` |
| POST | /providers | Create provider | `provider.manage` |
| PUT | /providers/{id}/credentials | Set/rotate secret (write-only) | `provider.manage` |
| POST | /providers/{id}/test | Health probe | `provider.manage` |
| GET/POST/PATCH | /models[/{id}] | Model registry & metadata | `provider.read/manage` |
| GET | /usage/models | Per-model usage stats | `usage.read` |

### 3.5 Tasks, runs, plans, nodes
| Method | URL | Purpose | P |
|---|---|---|---|
| GET/POST | /projects/{pid}/tasks | List/create task (Idem) | `task.read` / `task.create` |
| GET/PATCH | /projects/{pid}/tasks/{tid} | Detail/update | |
| POST | /projects/{pid}/tasks/{tid}/runs | Start TaskRun. Body: `{executionMode?, agentIds?, limits?, budget?}`; fails `scope_violation` if no approved, unexpired scope | `task.run` (Idem) |
| GET | /projects/{pid}/runs | List runs (filter `state,taskId`) | `task.read` |
| GET | /projects/{pid}/runs/{rid} | Run + summary counters | |
| GET | /projects/{pid}/runs/{rid}/graph | Current plan graph with node states (for visualizer) | |
| GET | /projects/{pid}/runs/{rid}/plans | Plan versions | |
| POST | /projects/{pid}/runs/{rid}/plans/{ver}/approve | Approve plan | `plan.approve` |
| POST | /projects/{pid}/runs/{rid}/plans/{ver}/reject | Reject with note | `plan.approve` |
| POST | /projects/{pid}/runs/{rid}/pause | Pause | `task.control` |
| POST | /projects/{pid}/runs/{rid}/resume | Resume | `task.control` |
| POST | /projects/{pid}/runs/{rid}/cancel | Cancel | `task.control` |
| GET | /projects/{pid}/runs/{rid}/nodes/{nid} | Node + attempts + output | |
| GET | /projects/{pid}/runs/{rid}/nodes/{nid}/attempts/{n}/events | Attempt trace (Pg) | |
| POST | /projects/{pid}/runs/{rid}/nodes/{nid}/retry | Manual retry of failed node | `task.control` |
| POST | /projects/{pid}/runs/{rid}/nodes/{nid}/attempts/{n}/resolve-unknown | Human resolution of `unknown` attempt; body `{decision:"treat_failed|treat_interrupted", note}` | `task.control` |
| POST | /projects/{pid}/runs/{rid}/nodes/{nid}/input | Provide human input / choose model override after refusal | `task.control` |
| GET | /projects/{pid}/runs/{rid}/result | Final result + conflicts + evidence refs | |
| GET | /projects/{pid}/runs/{rid}/compare | Model-comparison view | |
| GET | /projects/{pid}/agents/active | Live agent monitor snapshot | `task.read` |

### 3.5b Approvals
| Method | URL | Purpose | P |
|---|---|---|---|
| GET | /projects/{pid}/approvals | Pending/decided (filter `state,kind`) | `approval.read` |
| GET | /projects/{pid}/approvals/{id} | Full bound operation, diff vs previous, context | |
| POST | /projects/{pid}/approvals/{id}/decide | Body `{decision:"approve|reject", note, operationHash}` — server rejects if `operationHash` ≠ current (→ `409 state_conflict`, approval `superseded`) | `approval.decide` |
| GET/PUT | /projects/{pid}/approval-policies | Policies per operation category | `approval.manage` |

### 3.6 Security assessments, findings, vulnerability intelligence
| Method | URL | Purpose | P |
|---|---|---|---|
| POST | /projects/{pid}/assessments | Create assessment from template (code_review…); binds scope version | `assessment.create` |
| GET | /projects/{pid}/assessments[/{aid}] | List/detail with lifecycle stage (doc 12) | |
| POST | /projects/{pid}/assessments/{aid}/advance | Move to next stage (guards enforced) | `assessment.manage` |
| POST | /projects/{pid}/assessments/{aid}/close | Close (requires reviewed findings) | `assessment.manage` |
| ◐ GET/POST | /projects/{pid}/findings | List (filters `severity,status,cwe,cve,assignee`)/create manual finding | `finding.read/write` |
| ◐ GET/PATCH | /projects/{pid}/findings/{fid} | Detail/update (If-Match) | |
| ◐ POST | /projects/{pid}/findings/{fid}/transition | Lifecycle transition with note (`triaged→verified|false_positive|accepted_risk|remediated…`); `verified` requires reviewer ≠ producing agent | `finding.review` |
| ◐ POST | /projects/{pid}/findings/{fid}/links | Link related/duplicate findings | |
| ◐ GET/POST | /projects/{pid}/findings/{fid}/evidence | Evidence list/attach | |
| ◐ GET | /vuln-intel/search | Query CVE/CWE/CAPEC/ATT&CK references (`q,type`) | `knowledge.read` |
| ◐ GET | /vuln-intel/{type}/{id} | Reference detail + related concepts | |

### 3.7 Dictionary, knowledge graph, search
| Method | URL | Purpose | P |
|---|---|---|---|
| ◐ GET | /dictionary/terms | Search/list (`q,lang=en|fa,category,status`) | `knowledge.read` |
| ◐ GET | /dictionary/terms/{id} | Term detail (translations, definitions, relations, references) | |
| ◐ GET | /dictionary/terms/{id}/versions | Version history/diff | |
| ◐ POST | /dictionary/suggestions | Suggest new/changed term → review queue | `knowledge.suggest` |
| ◐ GET | /dictionary/review-queue | Pending reviews | `knowledge.review` |
| ◐ POST | /dictionary/review-queue/{id}/decide | Approve/reject/request-changes | `knowledge.review` |
| ◐ GET | /knowledge/graph | Subgraph (`rootId,depth<=3,relTypes`) | `knowledge.read` |
| ◐ GET | /knowledge/duplicates | Duplicate/conflict candidates | `knowledge.review` |
| ◐ POST | /search | Hybrid search (`q,scope:[dictionary|knowledge|findings|memory],lang,filters`) → results with citations; memory/findings automatically project-restricted | `search.use` |

### 3.8 Memory, skills, tools
| Method | URL | Purpose | P |
|---|---|---|---|
| ◐ GET/POST | /projects/{pid}/memory | List/propose memory record (always `candidate` if from agent) | `memory.read/write` |
| ◐ POST | /projects/{pid}/memory/{id}/review | Accept/reject/expire | `memory.review` |
| ◐ DELETE | /projects/{pid}/memory/{id} | Delete (audited) | `memory.manage` |
| ◐ GET/POST | /skills | Registry list/register | `skill.read/manage` |
| ◐ POST | /skills/{id}/versions | Upload version (starts validation + test pipeline) | `skill.manage` |
| ◐ POST | /skills/{id}/versions/{v}/approve \| /activate \| /rollback | Lifecycle (human approval required) | `skill.approve` |
| GET | /tools | Tool registry (access level, schema) | `tool.read` |

### 3.9 Reports, audit, usage, debugging
| Method | URL | Purpose | P |
|---|---|---|---|
| ◐ POST | /projects/{pid}/reports | Generate report (template, selection) | `report.create` |
| ◐ GET | /projects/{pid}/reports[/{id}] | List/detail | |
| ◐ POST | /projects/{pid}/reports/{id}/release | Approval-gated release | `report.release` |
| ◐ GET | /projects/{pid}/reports/{id}/export?format=pdf\|md\|docx | Export | |
| GET | /audit | Query audit (filters `actor,action,target,from,to`) | `audit.read` |
| GET | /audit/verify | Hash-chain verification result | `audit.read` |
| GET | /usage | Aggregated usage/cost (`groupBy=project|agent|model|day`) | `usage.read` |
| GET | /projects/{pid}/debug/runs/{rid} | Diagnostic summary (cause classification: confirmed/likely/possible/unknown) | `debug.read` |
| GET | /projects/{pid}/debug/attempts/{aid}/trace | Structured trace (developer view needs `debug.developer`) | |
| GET | /health/live, /health/ready | Probes (no auth, no details) | public |
| GET | /admin/health | Detailed: workers, providers, queue, Hermes capabilities | `admin.read` |

## 4. Real-time protocol
**Endpoint:** `GET /ws/v1/projects/{pid}` (WebSocket upgrade). Auth via session cookie (Origin must match allowlist) or short-lived one-time ticket from `POST /api/v1/ws-tickets` for API clients. Authorization checked at connect **and re-checked** on role/scope change events (server closes with code `4403`).

**Client → server messages:**
```json
{"op":"subscribe","topics":["runs","approvals","agents"],"runId":"uuid?","lastSeq":10231}
{"op":"ack","seq":10240}
{"op":"ping"}
```
**Server → client:** `{"op":"event","seq":…, …envelope from doc 11 §8}`, `{"op":"snapshot_required","reason":"gap_too_large"}`, `{"op":"pong"}`, `{"op":"error","code":"…"}`.

**Ordering:** per-project strictly increasing `seq`; delivered in order; duplicates possible → client ignores `seq ≤ lastSeq`.
**Reconnect/replay:** client reconnects with `lastSeq`; server replays persisted events `> lastSeq` (retention window, default 24 h hot); beyond that or on gap → `snapshot_required`; client refetches `/runs/{rid}/graph` + active-agents snapshot (each includes `asOfSeq`), then resubscribes from `asOfSeq`. Frontend reconstructs state = snapshot + ordered events.
**Backpressure:** per-connection bounded queue; slow consumers get `snapshot_required` rather than unbounded buffering. **Limits:** max 5 connections/user/project, heartbeat 20 s, idle timeout 60 s, message size 64 KB.
**Authorization of events:** events are filtered by project membership and permission (`debug` details only to `debug.developer`); redaction already applied before publish.

## 5. Internal (non-public) interfaces
- **Gateway facade:** `/gateway/v1/chat/completions` — internal network only, per-attempt token (doc 10).
- **REGIS MCP server:** internal network only, per-attempt token; tool list = the attempt's allowed tools (doc 17).

## 6. API test requirements (excerpt)
Every endpoint: unauthenticated → 401; wrong project → 404; insufficient role → 403; invalid body → 422 with field errors; idempotent replay; rate-limit 429; no secret in any response (automated response scanner); pagination stability under concurrent inserts; ETag/If-Match behavior; scope-dependent endpoints reject expired/unapproved scope.
