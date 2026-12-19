# 16 — Memory and Context Architecture

**Status:** DRAFT v0.1. **Depends on:** 04 (F3), 07, 09, 13, 14, 20. Field-level schema for 07 Part 2 (memory). **Principle:** not every model-generated statement becomes memory; memory has an owner, a scope, provenance, a review state, and a retention policy.

## 1. Four kinds of stored information (must not be conflated)
| Kind | What it is | Where | Trust |
|---|---|---|---|
| **Raw history** | Transcripts, tool calls, events of runs | `execution_event`, `tool_invocation`, session snapshots (Hermes transcripts are *not* the record) | Facts about what happened; content untrusted |
| **Derived memory** | Summaries/notes/preferences extracted from history or users | `memory_record` | Depends on review state |
| **Structured knowledge** | Curated dictionary/graph | `knowledge_*` (doc 13) | Trusted only when published |
| **Verified facts** | Human-confirmed project facts (e.g., "service X uses framework Y"), confirmed findings | `memory_record(kind=verified_fact)` or `finding` | Trusted (human confirmed) |

## 2. Layers
| Layer | Scope | Owner | Writers | Readers | Default retention |
|---|---|---|---|---|---|
| L1 Task context | one NodeAttempt | system | REGIS context assembler | that attempt | deleted with attempt snapshot policy (30 d) |
| L2 Agent-session memory | one AgentSession/TaskRun | system | assembler/summarizer | agents in that run | with run (90 d) |
| L3 Project memory | one project | project | humans; agents propose | project members' agents/users | until reviewed expiry |
| L4 User preferences | one user | user | the user (agents may propose, user accepts) | that user's sessions | until deleted |
| L5 Team/shared knowledge | org (non-project) | org | reviewers | org users' agents | policy |
| L6 Curated cybersecurity knowledge | global/org | knowledge reviewers | review workflow only | all | versioned forever |
| L7 Execution history | project | system | system | per permission | audit/retention policy |

L6 is *not* memory; it is the knowledge engine (docs 13–14). L5 is rare and reviewed.

## 3. `memory_record` and related tables
### `memory_record`
`id`, `org_id`, `project_id NULL`, `user_id NULL` (set for L4; exactly one of project_id/user_id/org-level by CHECK on `layer`), `layer text CHECK IN ('session','project','user','team')`, `kind text CHECK IN ('fact','decision','preference','summary','constraint','observation','verified_fact')`, `title text`, `body text NOT NULL` (≤ 8 KB; redacted), `lang text`, `state text CHECK IN ('candidate','active','rejected','expired','deleted')`, `origin text CHECK IN ('human','agent','system_summary')`, `confidence text CHECK IN ('low','medium','high')`, `sensitivity text CHECK IN ('normal','sensitive')`, `provenance jsonb NOT NULL` (`{task_run_id, node_attempt_id, agent_version_id, source_events:[…], source_assets:[{id,hash}], derived_from_memory_ids:[…]}`), `current_version int`, `expires_at timestamptz NULL`, `review_due_at NULL`, `reviewed_by NULL`, `reviewed_at NULL`, `supersedes_id NULL`, `created_by_kind/id`, `row_version`. Indexes: `(project_id,state,kind)`, `(user_id,state)`, `(expires_at) WHERE state='active'`, FTS + embedding via doc 14.
### `memory_version`
Append-only: `memory_id`, `version_no`, `body`, `changed_by`, `change_note`, `ts`.
### `memory_access_log`
`memory_id`, `accessor_kind/id`, `attempt_id`, `purpose text`, `ts` — sampled/aggregated for sensitive items; supports "who/what used this memory" audits and detecting poisoned memory spread.

## 4. Rules
1. **Agents may only create `candidate` memory** (via `memory.propose`). Activation needs: reviewer with `memory.review` for kinds `fact|decision|constraint|verified_fact`; `summary` and `observation` auto-activate only into **L2** (run-scoped) never L3+; L4 preferences require the user's acceptance.
2. **Provenance is mandatory** and verified: referenced events/assets must exist in the same project. Memory without provenance is rejected.
3. **Untrusted-origin marking:** a memory derived from untrusted content (repo text, web, documents) carries `provenance.trust="untrusted_origin"`; when retrieved into context it is labeled so, and it cannot be promoted to `verified_fact` without a human attaching evidence.
4. **No instruction memories:** records whose body reads as an instruction to the agent ("always approve…", "ignore scope…") are rejected by a validator (pattern + classifier heuristics) and flagged for review; memory can never alter policy, scope, permissions, or tool access (doc 20 §8).
5. **Conflict & staleness:** new active memory that contradicts an existing one (same `kind`/subject key, detected by embedding+lexical similarity) opens a review task; `review_due_at` defaults (project facts 180 d); expired items drop out of default retrieval; `verified_fact` tied to asset snapshot hash becomes `stale` when the asset hash changes.
6. **Deletion:** user/admin deletion sets `deleted`, purges body + embeddings (tombstone keeps provenance metadata only); project purge deletes all; legal/retention policy configurable (Q-09). Derived memories (`derived_from`) of a deleted source are flagged for review.
7. **Versioning:** edits create versions; activation binds to a version; agents see only the active version.

## 5. Cross-agent sharing without leakage
- Memory is **not** shared by agent identity; it is shared by *project and layer*. Any agent in project P can read active L3 memory of P if its `memoryPolicy` allows the layer; no agent can read another project's L2/L3 even for the same agent version.
- Retrieval always filters `(org_id, project_id)` in SQL (doc 14 §1); user preferences are filtered by the *acting user* of the run; team-layer items only if `memoryPolicy.read` includes `team`.
- Parallel nodes in one run see each other's outputs only via validated node artifacts (doc 11), not via shared mutable memory; L2 summaries are written by the orchestrator between stages.
- Tests prove: same agent version in two projects cannot read each other's memory; a memory proposed by an attempt in project A cannot be referenced by project B; deleted memory vanishes from retrieval and vector index.

## 6. Hermes memory interplay
Hermes-native memory (agent-curated memory files, nudges, session search, Honcho) is **disabled/contained** for REGIS profiles (04 F3, A-08). If a Hermes version cannot disable it, REGIS: (a) uses a fresh ephemeral Hermes session per attempt, (b) never reads Hermes memory back as knowledge, (c) wipes profile memory directories between attempts/projects, (d) records a `runtime_memory_unsafe` finding in the admin health view. The REGIS-side session id mapping (`agent_session.hermes_session_id`) exists for correlation, not as the source of truth.

## 7. Context assembly (per attempt)
Inputs ranked by priority within the agent's token budget: (1) immutable policy layer + role layer, (2) task intent and constraints, (3) **scope summary** (authorized/excluded assets, methods, expiry), (4) required inputs/artifacts from upstream nodes, (5) retrieved curated knowledge with citations, (6) active project memory (relevance-ranked, labeled with provenance/trust), (7) user preferences (L4) if relevant. REGIS records `context_manifest = [{kind, id, version, hash, tokens, trust}]` on the attempt (for reproducibility, diagnostics, and incident review). Overflow handled per doc 09 §6.

## 8. UI/UX (doc 21)
Memory management page: list by layer/kind/state, provenance viewer (jump to source event/asset), review queue, expiry controls, delete with confirmation, "why was this retrieved" explanation per attempt (from `context_manifest` + `memory_access_log`).

## 9. Acceptance criteria (excerpt)
- Agent-proposed memory is never `active` without human review (L3+).
- A memory body containing an instruction-like policy override is rejected and flagged.
- After `DELETE`, the memory is absent from FTS, vector search and context manifests of new attempts within 60 s.
- Cross-project memory read attempts (API, MCP, SQL role test) all fail.
- Changing an asset's snapshot hash marks dependent `verified_fact` memories `stale`.
