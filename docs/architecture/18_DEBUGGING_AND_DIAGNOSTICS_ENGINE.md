# 18 — Debugging and Diagnostics Engine

**Status:** DRAFT v0.1. **Depends on:** 03, 07, 10, 11, 20. **Principle:** the engine separates *observed facts* from *inferred causes*, and labels every cause with a confidence class. An LLM-generated hypothesis is never displayed as a confirmed fact.

## 1. Data foundation
- **Structured logs** (JSON, one line per event) with mandatory fields: `ts, level, service, module, event, msg, request_id, correlation_id, org_id, project_id, task_run_id, node_id, attempt_id, hermes_run_id, provider_id, model_key, error_kind, duration_ms`, plus `data` (redacted). Secrets/PII removed by `redact()` before emission.
- **Traces:** OpenTelemetry spans around API requests, claims, adapter calls, Gateway calls, MCP tool calls, DB-heavy operations; span attributes use the same correlation ids.
- **Execution events** (doc 11 §8) = the durable, ordered record; logs/traces are supplementary and may expire sooner.
- **Correlation:** one `correlation_id` created per user action/task run and propagated to workers, Hermes (via `X-Request-Id`-style header/metadata — verify support), Gateway, MCP, DB audit rows. Every error shown in the UI includes a copyable `requestId`.

## 2. Error taxonomy (shared by API, workers, Gateway, adapter)
| Class | Kinds (examples) | Typical retryability |
|---|---|---|
| `agent` | invalid_output, iteration_budget_exhausted, schema_violation, tool_loop_detected | repair once / ask human |
| `model` | context_overflow, refusal, content_filtered, quota_exhausted | refusal → human; others by policy |
| `provider` | rate_limited, provider_5xx, timeout, auth, connection | retry (infra kinds) |
| `runtime` | hermes_unavailable, run_unknown, run_interrupted, capability_mismatch, fallback_violation | reconcile-before-retry |
| `tool` | tool_denied, tool_timeout, tool_error, scope_violation, approval_required, output_too_large | per tool |
| `workflow` | dependency_failed, cycle_detected, plan_invalid, budget_exhausted, cancelled | no auto-retry |
| `infrastructure` | db_error, db_deadlock, pool_exhausted, redis_unavailable, disk_full, outbox_lag | retry/backoff |
| `worker` | lease_lost, worker_crash, heartbeat_missed | reclaim via reaper |
| `memory` | retrieval_failed, embedding_unavailable, memory_conflict | degrade gracefully |
| `integration` | import_failed, source_unreachable, ssrf_blocked | retry/skip |
Each error carries `kind`, `class`, `retryable`, `user_message` (plain language), `developer_detail` (redacted), `first_seen`, `occurrences`.

## 3. Diagnosis pipeline
```mermaid
flowchart LR
  E[Failure event] --> C[Collect context bundle]
  C --> R[Deterministic rule engine]
  R --> H[Hypotheses with evidence + confidence class]
  H --> L[Optional LLM explainer - labeled]
  H --> S[Diagnostic summary]
  L --> S
  S --> U[UI: user view / developer view]
```
1. **Context bundle** (read-only, redacted): the failing attempt, its events, last N log lines by correlation id, tool invocations, Gateway call records (status, latency, token counts, `served_model`), provider health at the time, worker/lease history, DB/queue metrics around the timestamp, context manifest, agent/skill/model versions.
2. **Rule engine:** deterministic rules map symptom patterns to causes, each rule specifying required evidence. Examples:
   - `finish_reason=length` + `context_overflow` + input tokens ≥ 95% of window ⇒ *confirmed*: context too large (evidence: token counts).
   - HTTP 429 from provider with `retry_after` and token-bucket exhaustion ⇒ *confirmed*: rate limit.
   - Lease expired + worker heartbeat gap + process restart event ⇒ *confirmed*: worker restart.
   - `requested_model ≠ served_model` ⇒ *confirmed*: fallback violation (policy).
   - Repeated identical tool calls ≥ N ⇒ *likely*: tool loop.
   - Invalid JSON output + the same model succeeded on this schema earlier ⇒ *possible*: prompt/context drift.
3. **Confidence classes (strict definitions):**
   - **Confirmed:** directly established by recorded evidence (a rule whose required evidence is all present; no inference).
   - **Likely:** multiple independent signals support it, but a plausible alternative remains untested.
   - **Possible:** consistent with some signals; weak/indirect evidence.
   - **Unknown:** insufficient evidence; engine says so and lists what data would help (e.g., enable debug capture).
4. **LLM explainer (optional, off by default for sensitive projects):** may turn the structured bundle into prose and suggest additional hypotheses **only as `possible`** with the label "AI-generated hypothesis"; it receives only redacted bundles via the Gateway under normal policy; it cannot raise a hypothesis's class — only rules with recorded evidence can mark `confirmed`/`likely`. Its output is stored as `generated_by='llm'` and visually distinct.
5. **Retry recommendations:** derived from error class + policy: `retry_now`, `retry_after(t)`, `retry_with_smaller_context`, `ask_human`, `do_not_retry (side effects)`, `fix_config(setting)`; each includes the *reason* and risk (e.g., "write-capable node; outcome unknown").
6. **Reproducibility package** (downloadable by developers, redacted): versions (REGIS build, agent, skill, model, Hermes pin), input hashes, context manifest, plan snapshot, event slice, sanitized request/response metadata (bodies only if debug capture was enabled), environment summary; enables replay in a test environment against stub providers.

## 4. Tables
### `diagnostic_report`
`id`, `org_id`, `project_id`, `subject_kind text CHECK IN ('task_run','node_attempt','provider','worker','system')`, `subject_id`, `trigger text`, `status text CHECK IN ('generated','reviewed')`, `summary_user text`, `summary_dev text`, `context_hash bytea`, `rules_version text`, `created_at`.
### `diagnostic_hypothesis`
`report_id`, `rank int`, `statement text`, `class text CHECK IN ('confirmed','likely','possible','unknown')`, `generated_by text CHECK IN ('rule','llm')`, `rule_id text NULL`, `evidence jsonb` (list of `{kind, ref, excerpt?}` — event ids, log refs, metrics), `missing_evidence jsonb`, `recommendation jsonb`. CHECK: `class IN ('confirmed','likely') ⇒ generated_by='rule' AND rule_id IS NOT NULL AND jsonb_array_length(evidence) > 0` (enforced in DB so an AI hypothesis can't be stored as confirmed).
### `error_occurrence` (aggregated)
`fingerprint bytea` (kind + normalized message + module), `first_seen`, `last_seen`, `count`, `sample_attempt_id`, `status text CHECK IN ('open','acknowledged','resolved')` — groups recurring errors for the admin view.

## 5. Views
**Normal platform user** ("What happened?"): run timeline in plain language, failed step highlighted, cause with confidence badge (Confirmed / Likely / Possible / Unknown), what you can do (retry/edit/ask admin), no internal identifiers beyond `requestId`, no stack traces, no raw prompts.
**Developer/admin** (permission `debug.developer`): full trace waterfall (spans), event slice with filters, Gateway call table (latency, tokens, served model, error kind), tool invocations with redacted params, lease/worker history, queue/outbox lag, context manifest diff between attempts, rule firing log with evidence, raw redacted logs by correlation id, reproducibility download, "compare with last successful run" diff.
**Debug console:** live tail filtered by project/run/attempt (authorized, redacted); search by `requestId`.
Neither view may expose secrets or cross-project data; developer view is still project-scoped and audited (viewing raw detail writes an audit event).

## 6. Operational diagnostics (system-level)
Admin health board: worker liveness, lease reclaim rate, outbox lag, DB pool saturation, slow queries, Redis status, provider health/breaker states, Hermes instance health/capabilities/conformance, disk usage, queue depth by project. Automatic diagnostic reports generated for: repeated worker crashes, provider breaker open > X min, outbox lag > threshold, Hermes conformance failure.

## 7. Acceptance criteria (excerpt)
- Inserting a `confirmed` hypothesis with `generated_by='llm'` is rejected by the database constraint.
- For each injected fault (provider 429, worker kill, context overflow, invalid JSON, fallback mismatch, DB deadlock), the engine produces the expected class and top hypothesis with the correct confidence (fault-injection suite).
- When evidence is missing, the report says `unknown` and lists missing data rather than guessing.
- User view never contains stack traces/secrets; developer view access is audited.
- A reproducibility package from a failed run, replayed on stubs, reproduces the same error kind.
