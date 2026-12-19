# 11 — Orchestration and Execution Engine

**Status:** DRAFT v0.1. **Depends on:** 03, 04 (F2, F4, F7, F8). **Feeds:** 07, 08, 09, 21, 22, 25.

## 1. Entity glossary (distinct, never conflated)

| Entity | Meaning |
|---|---|
| **Project** | Isolation boundary and workspace. |
| **Agent (definition/version)** | Configured identity: role, model assignment, tool permissions, limits, schemas. Immutable per version. |
| **Task** | What the user wants (intent, inputs, constraints). Reusable/re-runnable. |
| **TaskRun** | One execution of a Task. Owns the plan snapshot, budgets, final result. |
| **ExecutionPlan** | Versioned DAG for a TaskRun (plan v1, v2 after replanning). |
| **ExecutionNode** | A vertex in the plan: agent step, tool step, verification, aggregation, approval gate, or human-input. |
| **NodeAttempt** | One try of a node (retries create new attempts). Owns the Hermes run id, idempotency key, usage. |
| **AgentSession** | Conversational/context container for an agent within a TaskRun (maps to a Hermes session id). |
| **ToolInvocation** | One tool call made during an attempt (via MCP). |
| **ApprovalRequest** | A human decision bound to an exact operation. |
| **ExecutionEvent** | Immutable, ordered fact about what happened. |
| **FinalResult** | Validated, aggregated output of a TaskRun. |

## 2. State machines

### 2.1 TaskRun
```mermaid
stateDiagram-v2
  [*] --> draft
  draft --> planning: start
  planning --> awaiting_plan_approval: plan built, policy requires review
  planning --> queued: plan built, no review needed
  planning --> failed: planner failure (no retries left)
  awaiting_plan_approval --> queued: approved
  awaiting_plan_approval --> cancelled: rejected / cancelled
  queued --> running: first node claimed
  running --> pausing: pause requested
  pausing --> paused: all attempts at safe boundary
  paused --> running: resume
  running --> cancelling: cancel requested
  pausing --> cancelling: cancel requested
  paused --> cancelling: cancel requested
  cancelling --> cancelled: all attempts stopped
  running --> completed: all required nodes succeeded and result validated
  running --> completed_partial: policy allows partial; some nodes failed/skipped
  running --> failed: required node failed terminally
  running --> budget_exhausted: budget cap hit
  completed --> [*]
  completed_partial --> [*]
  failed --> [*]
  cancelled --> [*]
  budget_exhausted --> [*]
```

### 2.2 ExecutionNode
`pending → ready → queued → running → (succeeded | failed | skipped | cancelled)`, plus `running ⇄ waiting_approval`, `running ⇄ waiting_human_input`, `failed → queued` (retry, creates new attempt), and `blocked` (dependency failed, policy `fail_fast` or `continue`).

| Transition | Guard |
|---|---|
| pending→ready | all `depends_on` nodes `succeeded` (or `skipped` when edge is `optional`) |
| ready→queued | task run `running`; project and global caps allow; budget remaining ≥ node reservation |
| queued→running | worker holds a valid lease; attempt row created in the same transaction |
| running→waiting_approval | an ApprovalRequest in `pending` exists for this attempt |
| running→succeeded | output validated against `output_schema`; usage recorded |
| running→failed | typed error; `retryable` flag decides retry vs terminal |
| any non-terminal→cancelled | cancel requested and runtime confirmed stopped (or `unknown` resolved by human) |

### 2.3 NodeAttempt
`created → starting → running → (succeeded | failed | cancelled | timed_out | interrupted | unknown)`; `waiting_approval` and `waiting_human_input` as sub-states of running. `unknown` = runtime outcome unknowable (doc 04 F4); it **never auto-retries** for nodes whose tools include side-effecting (`write`) tools; read-only nodes may auto-retry after reconciliation.

### 2.4 ApprovalRequest
`pending → (approved | rejected | expired | superseded | cancelled)`. `approved` is valid only while `operation_hash` and `scope_version` still match; otherwise → `superseded`.

### 2.5 AgentSession
`open → (suspended | closed | failed)`. Closed sessions are immutable.

## 3. Plan model (DAG)

```json
{
  "plan_id": "uuid", "version": 1, "task_run_id": "uuid",
  "nodes": [
    {"key": "n1", "kind": "agent_step", "agent_version_id": "uuid",
     "inputs": {"from": ["task.inputs.repo_ref"]}, "output_schema_ref": "schemas/sast_findings@1",
     "limits": {"timeout_s": 900, "max_tokens": 120000, "max_tool_calls": 40},
     "retry": {"max_attempts": 2, "backoff": "exponential", "retry_on": ["provider_5xx","rate_limited","timeout"]}},
    {"key": "n2", "kind": "agent_step", "depends_on": [{"node":"n1"}], "agent_version_id": "uuid"},
    {"key": "g1", "kind": "approval_gate", "depends_on": [{"node":"n2"}], "policy": "report_release"},
    {"key": "v1", "kind": "verification", "depends_on": [{"node":"n2"}], "verifier_agent_version_id": "uuid", "independent_model": true},
    {"key": "a1", "kind": "aggregation", "depends_on": [{"node":"v1"},{"node":"g1"}]}
  ],
  "execution_mode": "dag"
}
```
Rules: acyclic (validated with topological sort); max nodes/plan configurable (default 200); node keys unique; every agent node references an immutable agent version; verification nodes must use a different model/provider than the producing node when `independent_model=true` (the planner may not downgrade this); plans are immutable once approved—changes create plan version N+1 and require re-approval if policy demands.

**Execution modes:** `sequential` (chain), `parallel` (no edges), `dag`, `hybrid` (DAG with parallel groups). All reduce to the DAG representation.

## 4. Scheduling, leases, concurrency

**Claim algorithm (worker loop):**
```sql
-- inside one transaction
SELECT id FROM execution_node
WHERE state='queued' AND (lease_expires_at IS NULL OR lease_expires_at < now())
  AND project_id NOT IN (SELECT project_id FROM project_exec_counters WHERE running >= max_parallel_nodes)
ORDER BY priority DESC, queued_at ASC
FOR UPDATE SKIP LOCKED LIMIT :batch;
-- then: set lease_owner, lease_expires_at = now()+lease_ttl, state='running',
-- insert node_attempt, increment counters, write outbox event
```
- Lease TTL default 60s; heartbeat every 20s; a worker that misses heartbeats loses the lease.
- Limits enforced at claim time: global workers, per-project parallel nodes, per-run parallel nodes, per-provider concurrency, per-model rate limits (token-bucket in Redis, authoritative counters in PG).
- Fairness: priority then FIFO with per-project round-robin to prevent starvation.
- Backpressure: Hermes HTTP 429/503 → node stays `running` attempt in `starting` retry with `Retry-After`; counts as neither failure nor retry attempt.

## 5. Reliability: events, recovery, idempotency

**Transactional outbox.** Every state change inserts an `execution_event` row (per-project `seq` assigned by a sequence-per-project allocator inside the same transaction) and an `outbox` row. The relay publishes to Redis pub/sub and marks `published_at`; publish is at-least-once. Consumers (WS gateway, notifications, diagnostics) dedupe by `(project_id, seq)`.

**Idempotency keys.** `node_attempt.idempotency_key = sha256(task_run_id | node_id | attempt_no)`; sent as Hermes `Idempotency-Key`. Tool calls from MCP carry `(node_attempt_id, tool_call_seq)` as a natural key so a replayed tool call returns the stored result instead of repeating a side effect.

**Recovery after process restart (reaper, runs every 15s and at boot):**
1. Find attempts `running|starting` whose lease expired.
2. For each, call adapter `status(hermes_run_id)`:
   - `completed|failed|cancelled` → ingest final result, transition normally.
   - `running` → re-attach event stream from last stored position; extend/reassign lease.
   - `interrupted` → read-only node: new attempt; write-capable node: mark `interrupted`, ask human.
   - `unknown` or unreachable → attempt `unknown`; read-only nodes retry after human-visible diagnostic; write-capable nodes require explicit `resolve-unknown` by a human.
   - no `hermes_run_id` recorded (crashed before start) → safe to start a new attempt (same idempotency key replays).
3. Emit `attempt.recovered` event with the decision reason.

**Duplicate/race handling:** all transitions use `UPDATE … WHERE state = :expected` (compare-and-swap) and check affected-row count; version column (`row_version`) on mutable aggregates; duplicate events ignored by unique `(project_id, seq)` and `(source, source_event_id)`; double-resume of a pause is a no-op.

**Pause/resume.** Hermes has no documented pause (doc 04 #10). Pause = stop new claims, request stop on active runs at safe boundaries, persist partial output + conversation snapshot in the AgentSession, mark `paused`. Resume = new attempt seeded with snapshot (`resume_of_attempt_id`). Side-effecting tools never replay without the natural-key check above.

**Cancellation.** Set `cancel_requested_at`; adapter `stop`; wait for `cancelled` terminal status with timeout; if the runtime does not confirm within `cancel_grace_s`, mark attempt `unknown` and expose human `force-detach` (REGIS stops listening and revokes the attempt's MCP token so it can no longer cause side effects).

**Per-attempt MCP credentials.** Each attempt gets a short-lived token bound to `(attempt_id, project_id, allowed_tools)`. Revoked on completion/cancel; this is what makes cancellation and approval invalidation technically effective even if the runtime misbehaves.

## 6. Budgets and limits
`budget`: `max_cost_usd`, `max_tokens`, `max_wall_s`, `max_tool_calls` at TaskRun, node and project/month levels. Reservation at claim; reconciliation from Gateway usage records. Exceeding → `budget_exhausted` (run) or node `failed(error=budget)`. Estimated cost uses model price metadata (doc 10) and is labeled *estimate* in UI until provider-reported usage is known.

## 7. Result handling
1. **Output validation:** JSON Schema/Pydantic validation; one automatic *repair* attempt allowed only as a clearly logged second attempt (never altering user intent or policy context); otherwise `invalid_output` error.
2. **Conflict detection:** aggregation compares structured outputs across nodes (same artifact, differing claims) and creates a `conflict` record shown to the human.
3. **Independent verification:** verification nodes receive claims + evidence, not the producer's reasoning, to avoid anchoring.
4. **Provider refusal:** recorded as `ModelRefusal` event with full original context reference; node → `waiting_human_input`; options offered: rephrase within policy by the human, choose a different model *explicitly approved by a human*, or abandon. No automatic cross-provider retry (doc 10).
5. **Partial results:** completed nodes' outputs are preserved and viewable even when the run fails.

## 8. Event catalogue (initial)
`task_run.created|planning|plan_ready|approved|started|paused|resumed|cancel_requested|cancelled|completed|failed|budget_exhausted`, `node.ready|queued|started|waiting_approval|succeeded|failed|retry_scheduled|skipped|cancelled`, `attempt.started|heartbeat_lost|recovered|unknown|interrupted`, `tool.requested|approved_required|completed|denied`, `approval.requested|decided|superseded|expired`, `model.refusal`, `usage.recorded`, `conflict.detected`, `result.validated|invalid`. Payload envelope:
```json
{"seq": 10231, "event_id": "uuid", "type": "node.started", "ts": "2026-12-01T10:00:00Z",
 "org_id":"…","project_id":"…","task_run_id":"…","node_id":"…","attempt_id":"…",
 "correlation_id":"…","data":{}, "redacted": true}
```

## 9. Acceptance criteria (excerpt; full list in doc 27)
- Killing a worker mid-node never produces two executions of a write-capable tool call (test with fault injection).
- After a full stack restart, every `running` attempt is reconciled within 60 s and none remains `running` without a lease.
- A changed parameter on an approved operation yields a new approval request and the old approval is `superseded`.
- 100 parallel queued nodes with a project cap of 5 never exceed 5 running per project.
- Cancel produces terminal state in ≤ `cancel_grace_s`, and the revoked MCP token rejects further calls.
