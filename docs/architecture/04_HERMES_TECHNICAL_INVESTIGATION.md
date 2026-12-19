# 04 — Hermes Technical Investigation

**Status:** DRAFT v0.1 (Phase 1 discovery). Evidence retrieved 2026-12-01.
**Owner:** Architecture. **Depends on:** nothing. **Feeds:** 03, 05, 09, 10, 11, 17, 19, 20.

---

## 1. Method, limits, and evidence grading

This investigation is based on the official Hermes documentation (including the raw `api-server.md` page from the project repository in full), search excerpts from other official doc pages, GitHub issues/PRs, and community sources.

**What was NOT done (honest limits):**
- No source checkout, no installed instance, no runtime test. Nothing here was executed.
- Only the API Server page was read in full. Other official pages (configuration, features overview, programmatic integration, Codex runtime) were seen only as search excerpts.
- The workspace of the person who commissioned this work was not accessible from this session, so "which Hermes is installed" is unresolved (see Q-01, Q-02).

**Evidence grades used in every table below:**

| Grade | Meaning |
|---|---|
| **A** | Official documentation or official repo text, read directly |
| **A-excerpt** | Official page, seen only as a search excerpt |
| **B** | Official GitHub issue/PR (maintainer or user report; may be stale or fixed) |
| **C** | Third-party/community page; treat as a lead, not a fact |

**Rule for the coding agent:** every row marked "Requires verification" must be verified against the pinned Hermes version (Section 7) before dependent code is written.

---

## 2. Which "Hermes"? (identification)

"Hermes" is ambiguous. Two distinct things exist under Nous Research:

1. **Hermes Agent** — an open-source (MIT) agent runtime/framework. Repo: `github.com/NousResearch/hermes-agent`; docs: `hermes-agent.nousresearch.com/docs`. [S-07, S-01]
2. **Hermes models** — Nous Research's LLM family. Not an agent runtime.

The REGIS brief says Hermes is "its agent runtime", so this document evaluates **Hermes Agent**. This is assumption **A-01** and needs the owner's confirmation (**Q-01**).

**Version:** UNRESOLVED. The docs describe a fast-moving project (the API Server page references a "July 2026" breaking change; community docs reference releases up to at least v0.14.0, and some community indexes are internally inconsistent about the version). Do not assume any API behavior outside a pinned version. See Section 7 for the pinning requirement.

---

## 3. What Hermes Agent is (as documented)

- A self-hosted agent with its own agent loop, 60+ built-in tools (community count, grade C), a skills system, agent-curated memory, MCP client support, subagent delegation, a cron scheduler, and many messaging-platform gateways. [S-01, S-07]
- It can be driven through: CLI/TUI, a messaging gateway, an **OpenAI-compatible API server**, an **ACP** stdio JSON-RPC server, a TUI-gateway JSON-RPC, and a web dashboard. [S-05, S-03]
- **For REGIS, the API Server is the integration surface** (language-agnostic HTTP + SSE; REGIS backend is Python/FastAPI). ACP/TUI-gateway are alternatives for tighter coupling but are stdio-bound and harder to scale.

---

## 4. Capability matrix against REGIS requirements

Classification vocabulary (from the brief): **Native**, **Config**, **Adapter**, **Custom**, **Not supported**, **Verify**.

| # | REGIS need | Class | Evidence | Notes / REGIS implication |
|---|---|---|---|---|
| 1 | Agent loop + tool use | Native | A: features overview [S-01] | Treat as an opaque execution engine for one agent session. |
| 2 | Multiple providers (OpenAI, Anthropic, OpenRouter, Nous Portal, custom OpenAI-compatible) | Native/Config | A-excerpt [S-02, S-11]; C | `base_url` can point at any OpenAI-compatible endpoint. |
| 3 | Google Gemini | **Verify** | Gemini appears only in a config example model string [S-02]; no provider doc seen | Do not rely on it. REGIS Provider Gateway can serve Gemini behind an OpenAI-compatible facade. |
| 4 | Per-request model/provider override | Native | A [S-03]: `model`, `provider`, `model_options` on chat/responses/runs/session-chat; static `model_routes` | On `/v1/chat/completions` and `/v1/responses`, a bare `model` is ignored unless `direct_model_requests: true`; `/v1/runs` always honors it. |
| 5 | Token usage reporting | Native | A [S-03]: run `usage` incl. cache read/write tokens; `runtime` shows the provider/model that actually served the turn | Enough to feed REGIS usage records; cost must still be computed by REGIS. |
| 6 | Streaming | Native | A [S-03]: SSE; `: keepalive` every 10s | Parsers must skip comment lines. |
| 7 | Structured (JSON-schema) outputs | **Verify** | Not seen | REGIS must validate all agent outputs itself regardless (Pydantic/JSON Schema) and treat invalid output as a failure class. |
| 8 | Run lifecycle: start, status, events, stop | Native | A [S-03]: `POST /v1/runs`, `GET /v1/runs/{id}`, `GET /v1/runs/{id}/events`, `POST /v1/runs/{id}/stop` | Stop is cooperative ("next safe interruption point"); status goes `stopping` → `cancelled`. |
| 9 | Run idempotency | Native (limited) | A [S-03]: `Idempotency-Key` on runs, 24h retention; conflicts → 409 `idempotency_key_conflict` | Docs explicitly say there is **no global exactly-once guarantee**. REGIS must dedupe at its own layer (Section 5, F4). |
| 10 | Pause/resume of a run | **Not supported** (as found) | Stop exists; no pause seen | REGIS "pause" = stop-at-boundary + resume as a new run seeded from persisted state. Verify whether `steer` can serve any purpose (route exists per [S-03], semantics unseen). |
| 11 | Restart recovery | Partial | A [S-03]: shutdown marks runs `interrupted`; after owner restart a run may report `unknown` and blocks later session work until `POST /v1/runs/{id}/resolve-unknown` | REGIS must own durable recovery; Hermes only reports honestly that outcome is unknown. |
| 12 | Concurrent execution | Native (capped) | A [S-03]: `max_concurrent_runs` default 10, `0` disables; excess → HTTP 429. A [S-01]: up to 10 concurrent subagents by default | Real throughput per VPS is unknown → load test (V-09). REGIS scheduler must honor 429 as backpressure. |
| 13 | Subagent delegation | Native | A [S-03] events `subagent.start/complete`; A [S-01] `delegate_task` | Delegation state lives inside Hermes (its own session DB), **not** in PostgreSQL. REGIS must not use it as the orchestration mechanism (F2). |
| 14 | Multi-tenant isolation | Native via profiles | A [S-03]: profile = isolated config, memory, sessions, skills, gateway; per-profile `API_SERVER_KEY`; `gateway.multiplex_profiles` routes `/p/<profile>/…`; runs scoped per profile (foreign id → 404) | Strong config/memory isolation primitive. **Tool-execution isolation (filesystem, processes, network) is not shown** → Verify (V-05). |
| 15 | RBAC / user accounts | Not supported | A [S-03]: single bearer key per profile | All user-level authN/authZ lives in REGIS. |
| 16 | Agent memory | Native, conflicts with REGIS policy | A [S-03] Honcho scoping via `X-Hermes-Session-Key`; A-excerpt [S-01] "agent-curated memory with periodic nudges"; C FTS5 session search | See F3. |
| 17 | Skills (SKILL.md, agentskills.io-compatible) | Native | A [S-07]; A [S-03] `GET /v1/skills` (read-only) | See F5; adapter required. |
| 18 | Skill self-authoring | Native, conflicts with REGIS policy | A-excerpt [S-02]: `skill_manage` tool; [S-01] "creates skills from experience" | Must be disabled/blocked for REGIS profiles. Config key to disable: **Verify**. |
| 19 | MCP client (stdio/HTTP) with tool filtering | Native | A-excerpt [S-01] | Primary extension point (F6). |
| 20 | MCP trust gating | Native | A [S-03]: write-capable tool on a server with `trust: untrusted` emits `approval.request`, parks run in `waiting_for_approval` | Useful defense-in-depth; not a substitute for REGIS scope enforcement. |
| 21 | Human approval of tool calls | Native (Hermes-scoped) | A [S-03]: `POST /v1/runs/{id}/approval` with `{request_id, execution_generation, choice}`; `choice` values seen: `once`, `deny`; stale generation → 409 | Hermes approvals are not bound to REGIS scope/params; REGIS Approval Engine is the authority (F7). Full list of `choice` values: Verify. |
| 22 | Toolset restriction per surface | Native (coarse) | A [S-03]: `GET /v1/toolsets` resolved for platform `api_server`; `hermes tools` configures per platform [S-11] | Per-run/per-agent allowlists: Verify. Safe fallback = one profile per permission class. |
| 23 | Workspace / working directory per run | **Not supported / Verify** | C only: Obsidian plugin README says `/v1/runs` has no per-run cwd | Treat as unsupported until verified (V-06). |
| 24 | File upload via API | Not supported | A [S-03]: file inputs → `400 unsupported_content_type`; inline images only | REGIS exposes project files to agents through its own MCP tools instead. |
| 25 | Fallback providers | Native | A [S-03]: run `runtime` names the fallback pair after a switch | **Conflicts with REGIS no-silent-cross-provider-retry rule.** See F8. |
| 26 | DAG / dependency orchestration | Not supported (as needed) | "Kanban (multi-agent worktree dispatch)" appears only in a Codex-runtime page excerpt [S-06] | Verify what Kanban is (V-10); REGIS orchestrator is custom regardless. |
| 27 | Observability | Native (basic) | A [S-03]: `/health`, authenticated `/health/detailed` (status+counts, no secrets), event stream; tool previews pass forced secret redaction and truncate to 500 chars | OpenTelemetry support: Verify. |
| 28 | Persistence | SQLite | A [S-03]: response store and state DB in SQLite | Per-profile local state → affects horizontal scaling and backup design (F9). |
| 29 | System prompt handling | Native | A [S-03]: frontend `system`/`instructions` is layered **on top of** Hermes' core prompt | REGIS cannot fully replace the core prompt via API; plan for prompt layering, not replacement. |
| 30 | Prompt-injection defenses | Not documented | — | REGIS responsibility (doc 20). |
| 31 | Install / deploy | Native, needs hardening | A [S-07]: `curl … | bash` installer; Linux/macOS/WSL2/native Windows | For REGIS, install from a pinned, verified artifact in a container build; never `curl | bash` at runtime. Official container image: Verify. |
| 32 | License | MIT | A [S-07] | — |

---

## 5. Findings that change the architecture

**F1 — Hermes is a runtime for single agent sessions, not an orchestration framework.**
It has runs, sessions, subagents, and cron, but no persisted DAG, no task/plan entities, and no multi-tenant RBAC. REGIS's Orchestrator, Task/TaskRun/ExecutionNode model, approvals, and audit must be REGIS-native, with PostgreSQL authoritative.

**F2 — Do not use Hermes `delegate_task` as REGIS's delegation mechanism.**
Delegation state, child sessions, and results live in Hermes's own store; REGIS could not guarantee recovery, auditing, or per-agent model/permission control. A REGIS "delegation" is a REGIS execution node that starts its own Hermes run. Hermes-internal subagents may exist *inside* one node and must be treated as opaque (surface `subagent.*` events as trace data only).

**F3 — Hermes memory conflicts with REGIS memory governance.**
REGIS forbids model-generated statements becoming trusted memory automatically. Hermes has agent-curated memory and optional Honcho user modeling. Required: disable or confine Hermes-native memory for REGIS profiles and serve memory through REGIS's own Memory service (as an MCP tool, read-mostly, project-scoped). Exact disable switches: Verify (V-04). If they cannot be disabled, REGIS must treat Hermes memory as an untrusted cache and never read it back as knowledge.

**F4 — Idempotency and recovery are partial; REGIS must supply exactly-once-effect semantics.**
Hermes provides idempotency keys and honest `unknown` states, but states there is no global exactly-once guarantee. REGIS must (a) generate one deterministic idempotency key per `ExecutionNode attempt`, (b) record the Hermes `run_id` transactionally with the attempt, (c) on restart reconcile each in-flight attempt via `GET /v1/runs/{id}`, and (d) treat `unknown` as a human-visible state that requires explicit `resolve-unknown`, never an automatic re-run of side-effecting work.

**F5 — Hermes skills ≠ REGIS skills.**
Hermes skills are instruction documents (SKILL.md, progressive disclosure) the agent loads on demand. REGIS skills are governed, versioned, permissioned, tested capabilities with schemas. Adapter design: an *approved* REGIS skill version compiles to (1) an MCP tool served by REGIS (the enforcement point) and optionally (2) a generated, read-only SKILL.md that tells the agent when to call it. Hermes-authored skills are never imported without passing the REGIS skill approval pipeline.

**F6 — Preferred extension point: REGIS-hosted MCP server.**
All REGIS-controlled capabilities (project file access, knowledge/dictionary search, finding submission, memory read, report fragments) are exposed to Hermes as MCP tools served by REGIS. Scope, permission, and audit checks execute inside REGIS, so enforcement is technical, not prompt-based. The Hermes profile for a node gets *only* that MCP server plus an explicitly minimal built-in toolset.

**F7 — Two approval layers, one authority.**
Hermes can park a run for an approval prompt. REGIS approvals must bind to exact operation + parameters + target + scope + execution context and be invalidated by parameter change. Design: REGIS tools check/request REGIS approvals *inside the MCP call* (authoritative). Hermes-native approval prompts, when they occur, are surfaced as REGIS `ApprovalRequest(kind=runtime_native)` and default to `deny` unless a human approves; the adapter must send the exact `request_id` and current `execution_generation`.

**F8 — Hermes provider fallback must be neutralized.**
REGIS forbids silent retry through another model after a refusal. Hermes can switch to a fallback provider on its own. Mitigations: (1) point Hermes at the **REGIS LLM Gateway** (`base_url`, OpenAI-compatible) so every model call passes through REGIS policy, usage tracking, refusal recording, and fallback rules; (2) disable Hermes fallback providers for REGIS profiles; (3) the adapter compares `runtime.requested` vs `runtime.provider/model` on every run and flags any mismatch as a policy violation. Caveat: the OpenAI-compatible path may lose provider-native optimizations (a community source says Anthropic native prompt-cache behavior does not apply there; grade C → Verify V-07).

**F9 — SQLite-per-profile and the API-server posture drive deployment shape.**
Hermes state is local SQLite per profile, and the API server "gives full access to hermes-agent's toolset, including terminal commands." Consequences: Hermes must run in its own locked-down container(s), bound to a private network, reachable only from REGIS workers, with a per-profile secret key; never exposed to the browser or the internet; state volumes must be included in backup design; horizontal scale means more Hermes containers, not a shared Hermes DB.

**F10 — Per-run workspace isolation is unproven.**
If `/v1/runs` cannot set a per-run working directory, filesystem isolation between projects cannot rely on Hermes. Fallback design: no filesystem tools at all for security-analysis agents; all project content is delivered through REGIS MCP tools that resolve to project-scoped storage. If file tools are ever enabled, use a dedicated container per project/run with a mounted, read-only, project-scoped volume.

---

## 6. Preliminary integration design (to be finalized in 09 and 11)

```mermaid
flowchart LR
  UI[Next.js UI] -->|REST + WS| API[REGIS API]
  API --> ORCH[Orchestrator]
  ORCH -->|node lease| WK[Worker]
  WK --> ADP[Hermes Runtime Adapter]
  ADP -->|HTTP+SSE /v1/runs| HP[Hermes profile container<br/>private network only]
  HP -->|LLM calls base_url| GW[REGIS LLM Gateway]
  GW --> PROV[(OpenAI / Anthropic / Gemini / compat)]
  HP -->|MCP tools| MCP[REGIS MCP server<br/>scope + approval + audit enforcement]
  MCP --> PG[(PostgreSQL)]
  ADP -->|events, usage| PG
```

**Adapter contract (REGIS `RuntimeAdapter` interface ↔ Hermes):**

| REGIS operation | Hermes call | Persisted in PostgreSQL |
|---|---|---|
| `start(node_attempt)` | `POST /v1/runs` with `Idempotency-Key = node_attempt.idempotency_key`, `session_id` = REGIS agent_session id, `model`/`provider`/`model_options`, `instructions` | `hermes_run_id`, request hash, started_at (same transaction as attempt state change) |
| `stream(node_attempt)` | `GET /v1/runs/{id}/events` (SSE) | normalized `execution_event` rows with monotonically increasing per-run `seq` |
| `status(node_attempt)` | `GET /v1/runs/{id}` | reconcile attempt state; capture `usage`, `runtime` |
| `cancel(node_attempt)` | `POST /v1/runs/{id}/stop` | state `cancelling` → `cancelled` |
| `resolve_native_approval(req, decision)` | `POST /v1/runs/{id}/approval` with exact `request_id`, `execution_generation`, `choice` | approval record + audit event |
| `resolve_unknown(attempt)` | `POST /v1/runs/{id}/resolve-unknown` (human-confirmed only) | audit event |
| `capabilities()` | `GET /v1/capabilities` | cached per Hermes instance; gate features on it |
| `health()` | `GET /health`, `GET /health/detailed` | feeds worker/provider health metrics |

Note: because the API server has run-level admission queues and a concurrent-run cap, the adapter must treat HTTP 429 and 503 (`runtime_draining`, `storage_unavailable`, with `Retry-After`) as retryable backpressure and never as node failure.

---

## 7. Verification plan (must be completed before implementation of dependent modules)

| ID | Verify | Method | Blocks |
|---|---|---|---|
| V-01 | Exact Hermes version/commit to pin; supported Python/Node/OS; container image availability | Read repo tags/releases, install in a clean container, record `--version` output | everything |
| V-02 | `/v1/runs` request schema in the pinned version (accepted fields, `steer` semantics) | Read `gateway/platforms/api_server.py`; contract tests | adapter |
| V-03 | Full set of approval `choice` values and which tools trigger approvals | Read source + test | F7 |
| V-04 | Config to disable agent-curated memory, memory nudges, Honcho, and `skill_manage` | Read `hermes_cli/config.py`, test | F3, F5 |
| V-05 | Tool-execution isolation options (terminal backends, which are sandboxed) | Official docs + test inside container | doc 20 |
| V-06 | Per-run workspace/cwd; behavior of file tools under `/v1/runs` | Test | F10 |
| V-07 | Behavior with `base_url` pointed at REGIS Gateway: tool calling, streaming, reasoning fields, caching | Spike with a stub gateway | doc 10 |
| V-08 | How to disable fallback providers; exact trigger conditions | Docs + test with a stub gateway that returns refusals/5xx | F8 |
| V-09 | Concurrency/throughput per container (memory per run, CPU) at cap 10 and above | Load test | doc 23 |
| V-10 | What "Kanban (multi-agent worktree dispatch)" is and whether it is relevant | Read docs | doc 11 |
| V-11 | Gemini support path | Docs + test | doc 10 |
| V-12 | OpenTelemetry/structured-log support | Docs + test | doc 24 |
| V-13 | Structured-output / JSON-schema support | Docs + test | doc 09 |
| V-14 | `/v1/runs` + session continuity (issue #84406 reported runs ignoring `X-Hermes-Session-Id`; current docs say runs load session history) | Test on pinned version | adapter |

**Pinning rule:** the coding agent records the pinned Hermes version and commit hash in `docs/decisions/ADR-0001-hermes-pin.md` and adds a CI contract-test suite that runs against that exact version. Upgrades happen only through a PR that re-runs the contract tests.

---

## 8. Source register (Hermes)

| ID | Source | Grade |
|---|---|---|
| S-01 | Features Overview — https://hermes-agent.nousresearch.com/docs/user-guide/features/overview | A-excerpt |
| S-02 | Configuration — https://hermes-agent.nousresearch.com/docs/user-guide/configuration | A-excerpt |
| S-03 | API Server (read in full, raw from repo) — https://raw.githubusercontent.com/NousResearch/hermes-agent/main/website/docs/user-guide/features/api-server.md (rendered: https://hermes-agent.nousresearch.com/docs/user-guide/features/api-server) | A |
| S-05 | Programmatic Integration — https://hermes-agent.nousresearch.com/docs/developer-guide/programmatic-integration | A-excerpt |
| S-06 | Codex app-server runtime — https://hermes-agent.nousresearch.com/docs/user-guide/features/codex-app-server-runtime | A-excerpt |
| S-07 | Repository — https://github.com/NousResearch/hermes-agent | A-excerpt |
| S-08 | Issue #84406 (`/v1/runs` vs session id) — https://github.com/NousResearch/hermes-agent/issues/84406 | B |
| S-09 | PR #20199 (`X-Hermes-Session-Key`) — https://github.com/NousResearch/hermes-agent/pull/20199 | B |
| S-10 | Issue #24445 (Codex subagent provider) — https://github.com/NousResearch/hermes-agent/issues/24445 | B |
| S-11 | Quickstart — https://hermes-agent.nousresearch.com/docs/getting-started/quickstart | A-excerpt |
| S-12 | Community: fast.io guides, mudrii/hermes-agent-docs, hermes-desktop SKILL.md, apiyi docs, Obsidian plugin README, browser-extension wiki | C |
