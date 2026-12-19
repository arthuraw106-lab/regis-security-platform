# 22 — Real-time Event Architecture

**Status:** DRAFT v0.1. **Depends on:** 03, 05 (D-08, D-09), 07 (`execution_event`, `outbox`), 08 §4, 11 §5/§8, 21. **Goal:** reliable, ordered, authorized live updates; clients can always reconstruct exact state after disconnects; PostgreSQL remains the source of truth, Redis is a non-authoritative accelerator.

## 1. Pipeline
```mermaid
sequenceDiagram
  participant S as Service (orchestrator/adapter)
  participant PG as PostgreSQL
  participant R as Outbox relay
  participant RD as Redis pub/sub
  participant G as WS gateway (N instances)
  participant C as Client
  S->>PG: TX: state change + execution_event(seq) + outbox row
  R->>PG: poll unpublished outbox (SKIP LOCKED)
  R->>RD: PUBLISH project:{pid} {event}
  R->>PG: mark published
  RD-->>G: event
  G->>G: authorize + filter + redact-check
  G-->>C: {op:"event", seq, ...}
  C->>G: {op:"ack", seq}
```
Properties: **at-least-once** delivery to gateways; clients dedupe by `seq`; per-project total order by `seq`; events are never created outside the DB transaction that changed state (no phantom events); relay crash only delays delivery.

## 2. Sequence allocation
- `project_event_seq(project_id, last_seq)` row updated within the event-writing transaction (`UPDATE … SET last_seq = last_seq + 1 RETURNING`). It serializes event writes **per project** (acceptable at expected volume; hot-project contention is monitored). Gaps are possible after rollbacks only if the counter was updated in an aborted transaction—which cannot happen because the update is part of the same transaction (rolled back with it); gaps from *deleted* events are not allowed (append-only). The client treats any observed gap as a replay trigger anyway.
- Alternative if contention proves a bottleneck: per-run sequences + project-level `(ts, event_id)` ordering — decision deferred to load test (R-22-01).

## 3. Event envelope and catalogue
Envelope fixed in doc 11 §8: `{seq, event_id, type, ts, org_id, project_id, task_run_id?, node_id?, attempt_id?, correlation_id, data, redacted}`. Types: task_run.*, node.*, attempt.*, tool.*, approval.*, model.refusal, model.fallback_used, usage.recorded, conflict.detected, result.*, plus: `finding.created|updated|transitioned`, `knowledge.review_task.opened|decided` (org-scoped topic), `scope.approved|revoked|expiring`, `skill.state_changed`, `provider.health_changed`, `system.notice`. `data` schemas are versioned (`schema_version` in envelope); unknown fields ignored by clients; unknown event types ignored but acknowledged.
**Size:** ≤ 16 KB per event; large payloads (tool outputs, text deltas) are **references** (`resultRef`) fetched via REST, except streamed token deltas which use a separate lossy channel (§6).

## 4. Topics and authorization
Topics: `project:{pid}:runs`, `project:{pid}:approvals`, `project:{pid}:agents`, `project:{pid}:findings`, `org:{oid}:knowledge`, `org:{oid}:system` (admin).
- Authorization at connect (session/ticket → principal → permissions) and per subscription; each event filtered by permission class (`debug`-class event details only to `debug.developer`).
- **Revocation:** on role change, membership removal, scope revocation affecting visibility, or session logout, an internal `authz.changed(principal)` message makes gateways re-evaluate and close affected sockets with `4403` within 5 s.
- Origin allowlist check; WS tickets single-use, 30 s TTL.
- Redaction already applied at event creation; gateway performs a defensive secret-pattern scan in test/CI builds (and sampled in production) — violations raise security alerts.

## 5. Replay, reconnection, snapshots
- Client stores `lastSeq` per project. On (re)connect it sends `subscribe{lastSeq}`.
- Server logic: if `lastSeq` within retention (hot window, default 24 h or N events) → replay `seq > lastSeq` from `execution_event` in order (rate-limited batches), then switch to live stream with a handoff that prevents loss/duplication (subscribe to Redis first, buffer, replay from DB up to `max_seq_at_subscribe`, then flush buffer deduped by seq). Else → `snapshot_required`.
- **Snapshot endpoints** return state `asOfSeq`: `/runs/{rid}/graph`, `/agents/active`, `/approvals?state=pending`, `/findings` pages. Client applies snapshot, then subscribes from `asOfSeq`. Reducers are **idempotent** and order-checked (ignore `seq ≤ applied`).
- **Gap detection:** received `seq > applied+1` → request replay for the gap; if replay unavailable → snapshot.
- **Backpressure:** per-connection bounded queue (e.g., 1,000 events); overflow → drop connection state and send `snapshot_required` (never silently drop).
- **Heartbeats:** server ping every 20 s; client must pong within 40 s; idle > 60 s closed. Client reconnects with exponential backoff + jitter (cap 30 s).
- **Close codes:** `4401` unauthenticated, `4403` forbidden/revoked, `4408` ping timeout, `4429` rate-limited, `4500` server error (retry), `1001` going away on deploy (client reconnects immediately with jitter).

## 6. Streaming of agent output (best-effort channel)
Token/message deltas from Hermes SSE (`message.delta`, `tool.started/completed` previews) are forwarded as **ephemeral events** (`stream.delta`) with `streamId` and per-stream `chunkNo`, **not persisted as execution events** (only a final result and checkpoints are). They may be lost on disconnect; the final output arrives via the persisted `node.succeeded`/result reference. UI marks streamed text as "live preview". Deltas are redacted and size-capped; rate-limited per attempt to protect browsers.

## 7. Multi-instance and scaling
- N WS gateway instances subscribe to Redis channels; no sticky sessions required (replay is DB-backed). Redis loss → gateways fall back to **DB polling of `execution_event` by `seq`** (cursor per project) at 1 s intervals until Redis recovers, so live updates degrade but never stop; clients see a "degraded (delayed)" indicator via `system.notice`.
- Relay is single-active (advisory-lock leader) with standby; relay lag metric alerts (doc 24).
- Limits: max connections/instance and per user (doc 08 §4); memory budget per connection.
- Future: partition topics by project hash across Redis shards or replace pub/sub with a log (Streams/other) — only if load tests demand.

## 8. Failure scenarios (each has a test)
| Scenario | Expected behavior |
|---|---|
| Relay crash after publish before marking published | Duplicate publish; clients ignore duplicate `seq` |
| Redis down | DB polling fallback; no event loss; delayed delivery |
| Gateway restart | Clients reconnect, replay from `lastSeq` |
| Client offline 10 min | Replay (within retention) else snapshot; final state identical to fresh load |
| Slow client | Bounded queue overflow → `snapshot_required` |
| Out-of-order delivery across relay retries | Gateway orders per project by `seq` using small reorder buffer (≤ 2 s) else triggers gap replay |
| Permission revoked mid-stream | Socket closed `4403`; later subscription denied |
| Event for another project published to wrong channel (bug) | Gateway verifies `project_id` equals topic; mismatch dropped + alert |
| Event store retention exceeded | `snapshot_required` |

## 9. Retention
`execution_event` hot retention (default 180 d) partitioned monthly (07 §5); WS replay window 24 h (configurable, ≤ hot retention); archived events remain queryable via REST for audit/diagnostics.

## 10. Acceptance criteria (excerpt)
- Randomized fault test (kill relay/Redis/gateway/client at random points during 1,000-node run) → every client ends with state equal to a fresh snapshot; zero missing or reordered applied events.
- No event is visible to a client lacking permission for its project/class (authorization fuzz test).
- Duplicate-delivery test: injecting each event 3× does not change client state.
- Close-and-revoke: removing a user's project membership disconnects their sockets within 5 s.
