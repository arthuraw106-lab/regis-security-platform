# 32 — Notifications and Usage Budgets

**Status:** DRAFT v0.1. **Depends on:** 03 (`notifications`, `usage` modules), 07 (`notification`, `usage_record`, project `exec_limits`), 10 §8, 11 §6, 22, 24. Two small but cross-cutting subsystems: telling humans what needs attention, and keeping cost/limits under control.

## Part A — Notifications

### A1. Principles
Notifications are **derived from events** (never a parallel source of truth); they are project-scoped and permission-filtered; they never contain secrets or raw model output beyond short redacted summaries; they link to the authoritative screen.

### A2. Triggers (event → notification)
| Event | Recipients | Severity | Dedupe key |
|---|---|---|---|
| `approval.requested` | users holding the kind-specific permission (doc 07 permission catalog) in the project | warning | `approval:{id}` |
| `approval.decided` / `superseded` / `expired` | requester, run owner | info/warning | `approval:{id}:{state}` |
| `task_run.completed|failed|budget_exhausted|cancelled` | run creator, project leads (failure only) | info/critical | `run:{id}:{state}` |
| `node.waiting_human_input` (incl. `model.refusal`) | run creator | warning | `node:{id}:input` |
| `attempt.unknown` | project leads, admins | critical | `attempt:{id}:unknown` |
| `scope.expiring` (7 d, 1 d), `scope.revoked`, `scope.expired` | scope owner, leads | warning/critical | `scope:{id}:{kind}` |
| `finding.created` (High/Critical, human-visible stages), `finding` assigned/overdue | assignee, leads | warning | `finding:{id}:{kind}` |
| `knowledge.review_task.opened` | holders of `knowledge.review` | info | `review:{id}` |
| `knowledge` outdated/conflict flags | curators | info | `flag:{id}` |
| `skill.state_changed` (pending_approval, revoked) | holders of `skill.approve`/owner | warning | `skill:{id}:{state}` |
| `provider.health_changed` (breaker open), `policy_violation` | admins | critical | `provider:{id}:{state}` |
| `budget.threshold` (50/80/100%) | project leads, admins | warning/critical | `budget:{scope}:{pct}:{period}` |
| `system.notice` (degraded realtime, backup stale) | admins | warning/critical | `sys:{kind}` |

### A3. Mechanics
- A `notifications` consumer subscribes to the event stream (same ordered log as realtime) and writes `notification` rows (unique `(user_id,dedupe_key)` prevents duplicates after replays).
- Recipient resolution at creation time using current memberships/permissions; later permission loss hides the notification (query-time filter).
- Channels: **in-app** (MVP; delivered live via WS topic `user:{uid}:notifications` + REST list), **email** (V1; operator-configured SMTP; digest and immediate modes; content minimal with deep link, no finding details), **webhook** (V1; for chat/ticketing; signed with HMAC, retries with backoff, per-endpoint allowlist, no sensitive payloads). Delivery attempts logged; failures never block the originating workflow.
- Preferences per user: channel per kind, quiet hours, digest frequency; org-level mandatory kinds (e.g., critical security) cannot be fully muted.
- Rate limiting and batching: collapse bursts (e.g., 50 `finding.created` → one summary), max N notifications/min/user.
- Retention: 90 days (doc 07 §10); read state per user.

### A4. API/UI
`GET /notifications`, `POST /notifications/{id}/read`, preferences endpoints (`GET/PUT /users/me/notification-preferences`, added to doc 08 §3.1), bell menu with unread count, approvals badge (pending count from approvals API), notification center page.

### A5. Tests
Dedupe under event replay; permission filtering (no cross-project leakage); webhook signing and SSRF-safe delivery (egress proxy, allowlist); burst collapsing; mandatory kinds cannot be disabled; delivery failure isolation.

## Part B — Usage tracking and budgets

### B1. Data
`usage_record` (07 §6) per Gateway call; `task_run.budget`/`limits`; `project.exec_limits`; org-level monthly budget in `organization.settings`. Aggregates are materialized hourly/daily (`usage_rollup_hour/day` tables: `project_id, agent_key, model_id, provider_id, period_start, calls, input_tokens, output_tokens, cached_tokens, cost_estimate_usd, refusals, errors`) via a scheduler job; rollups are rebuildable from raw records.

### B2. Budget model
| Level | Fields | Enforcement point |
|---|---|---|
| Org monthly | `max_cost_usd`, `max_tokens` | Gateway pre-call check + scheduler claim check |
| Project monthly | `monthlyBudgetUsd`, `maxTokens` | same |
| TaskRun | `max_cost_usd`, `max_tokens`, `max_wall_s`, `max_tool_calls` | orchestrator reservation at claim; Gateway call-time check |
| Node/agent | limits from agent version | adapter + Gateway |
| Provider/model | RPM/TPM, concurrency | Gateway token buckets |
**Reservation/reconciliation:** at claim, reserve `estimate = min(agent limit, historical p90 for this agent+model)`; Gateway decrements actual usage as calls complete; remainder released on attempt end. If a call would exceed the remaining budget → typed `budget_exhausted` (run/node fails or asks human to raise budget with an approval-bound change). Concurrent attempts share the run budget through row-level atomic decrement (`UPDATE … SET spent = spent + :x WHERE spent + :x <= cap`).
**Cost estimation:** price metadata (07 `model`) × tokens; UI labels "estimate" with `price_as_of`; provider-reported usage reconciles; unknown price → cost shown as "unknown", budgets then enforced on tokens only (and a warning is raised).
**Thresholds:** 50/80/100% generate notifications; 100% blocks new claims for that scope (running attempts complete up to their reserved limits) unless an admin raises the budget (audited).

### B3. Anomaly and runaway protection
Loop detection (repeated identical tool calls/prompts), per-attempt max iterations/tool calls, spike alerts (tokens/min per project vs baseline), emergency **kill switch**: admin can suspend a project's executions or a provider globally (state change + audit + immediate token revocation).

### B4. Reporting
Dashboards (doc 24 §3 #9) and `/usage` API: group by project/agent/model/day; export CSV (permission `usage.read`); chargeback-style views per project; forecast of month-end spend from burn rate (labelled estimate).

### B5. Tests
Concurrency: N parallel attempts never exceed the run budget beyond reservation slack (AC-ORC-07); reservation release on failure/cancel; unknown-price handling; threshold notifications fire once per period; kill switch revokes tokens ≤ 5 s; rollup rebuild equals incremental result; budget raise requires permission and audit.
