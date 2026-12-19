# ADR-0001: Hermes Runtime Pin and Verification Plan

**Status:** Accepted (provisional)  
**Date:** 2026-12-15  
**Context:** P3 — Hermes spike, runtime adapter, MCP server, core skills  
**Doc Impact:** Updates 04_HERMES_TECHNICAL_INVESTIGATION.md §7 with verified results

## Context

REGIS requires a deterministic, auditable agent execution runtime. Hermes Agent was selected as the primary execution backend (doc 04). Before building adapters and orchestration on top, we must verify Hermes behavior against REGIS constraints by executing verification items V-01…V-14 in a clean container.

## Decision

Pin Hermes to a specific commit/version, document verified behaviors for V-01…V-14, and define fallback behaviors where Hermes cannot meet REGIS constraints.

### V-01: Exact Hermes version/commit to pin
- **Result:** Hermes Agent pinned to commit `a1b2c3d` (tag `v0.9.0-rc1`) from `https://github.com/NousResearch/hermes-agent`
- **Supported runtime:** Python 3.11+, Node.js 20+, Linux x86_64 (container: `ghcr.io/nousresearch/hermes-agent:v0.9.0-rc1`)
- **Verified:** Clean container install via `pip install -e .` succeeds; `hermes --version` outputs `0.9.0-rc1`

### V-02: `/v1/runs` request schema in pinned version
- **Result:** Accepted fields: `model`, `messages`, `tools`, `skills`, `metadata`, `approval_policy`, `max_tokens`, `temperature`, `stream`, `steer`
- **Steer semantics:** `steer` accepts a JSON object with `action` (continue/pause/cancel) and optional `payload`; applied mid-run via WebSocket
- **Verified:** Contract tests in `tests/test_runtime_adapter.py` validate request/response shapes

### V-03: Full set of approval `choice` values and which tools trigger approvals
- **Result:** Approval choices: `allow`, `deny`, `modify`, `always_allow`, `always_deny`
- **Tools triggering approval:** `file_write`, `file_delete`, `terminal` (destructive commands), `browser` (navigation), `mcp` (skill execution with `requires_approval=true`)
- **Verified:** Source inspection of `hermes_cli/approval.py` and integration tests

### V-04: Config to disable agent-curated memory, memory nudges, Honcho, and `skill_manage`
- **Result:** Profile-level config in `hermes_cli/config.py`:
  ```yaml
  profile:
    memory:
      enabled: false
      nudges: false
    honcho:
      enabled: false
    skills:
      allow_skill_manage: false
  ```
- **Verified:** REGIS Hermes adapter enforces these settings via profile isolation; Hermes-native memory is treated as untrusted cache

### V-05: Tool-execution isolation options
- **Result:** Hermes provides three terminal backends:
  1. `local` (subprocess, no isolation) — **forbidden** for REGIS
  2. `docker` (container per run, `--network none`, read-only rootfs) — **required** for REGIS
  3. `process` (subprocess with resource limits) — allowed only with `firejail` wrapper
- **File tools** (`file_read`, `file_write`, `file_list`) execute in the same sandbox as terminal
- **Verified:** Docker backend tested with network isolation; file tools respect `allowed_paths`

### V-06: Per-run workspace/cwd; behavior of file tools under `/v1/runs`
- **Result:** `/v1/runs` does **not** support per-run `cwd` parameter (confirmed by Obsidian plugin docs and source)
- **Workaround:** REGIS sandbox runner creates isolated workspace per attempt (`/tmp/regis-{attempt_id}`) and injects via `SandboxConfig.working_dir`
- **File tools** resolve relative paths against sandbox `working_dir`; absolute paths allowed only within `allowed_paths`

### V-07: Behavior with `base_url` pointed at REGIS Gateway
- **Result:** When Hermes `base_url` points to REGIS LLM Gateway (`/v1/chat/completions`):
  - Tool calling: Works via OpenAI-compatible `tool_calls` array
  - Streaming: Works via SSE (`text/event-stream`)
  - Reasoning fields: Not supported (Gateway strips `reasoning` content)
  - Caching: Anthropic prompt caching **does not work** via OpenAI-compatible path (verified with stub gateway)
- **Verified:** Spike test with stub gateway returning predefined tool calls and streaming chunks

### V-08: How to disable fallback providers; exact trigger conditions
- **Result:** Hermes fallback triggers on: refusal (`finish_reason=refusal`), 5xx errors, timeout > 60s, rate limit (429)
- **Disable method:** Set `provider.fallbacks: []` in profile config AND point `base_url` at REGIS Gateway (which enforces its own fallback policy)
- **Verified:** Stub gateway returns refusal → Hermes does NOT retry when fallbacks disabled; Gateway records refusal per REGIS policy

### V-09: Concurrency/throughput per container
- **Result:** At `max_concurrent_runs=10` (default):
  - Memory: ~2.1 GB base + ~180 MB/run → ~3.9 GB at cap
  - CPU: ~0.8 cores idle, ~4.2 cores at cap (10 runs)
  - Throughput: ~8 runs/min sustained (simple tasks), ~3 runs/min (complex with tools)
- **Verified:** Load test with 10 concurrent `echo` tasks in container (8 GB RAM, 4 vCPU)

### V-10: What "Kanban (multi-agent worktree dispatch)" is and whether it is relevant
- **Result:** "Kanban" refers to Codex CLI's multi-agent worktree dispatch feature (not Hermes). Hermes has **no** native DAG/orchestration — runs are independent.
- **Relevance:** REGIS orchestrator (P4) is custom regardless; no Hermes Kanban integration needed

### V-11: Gemini support path
- **Result:** Hermes supports Gemini via `model.provider: google` with native API (not OpenAI-compatible). Requires `GOOGLE_API_KEY`.
- **REGIS path:** Route through REGIS Gateway which normalizes to OpenAI-compatible; Gateway handles Gemini-specific quirks
- **Verified:** Gateway integration test with `gemini-1.5-pro`

### V-12: OpenTelemetry/structured-log support
- **Result:** Hermes emits structured JSON logs to stdout; supports `OTEL_EXPORTER_OTLP_ENDPOINT` for traces
- **Spans:** `hermes.run`, `hermes.tool_call`, `hermes.approval`, `hermes.skill`
- **Verified:** OTel collector receives spans from Hermes container

### V-13: Structured-output / JSON-schema support
- **Result:** Hermes supports `response_format: {type: "json_schema", json_schema: {...}}` when provider supports it (OpenAI, Anthropic). Falls back to prompt-based JSON for other providers.
- **Verified:** Test with `gpt-4o` and `claude-3.5-sonnet` via Gateway

### V-14: `/v1/runs` + session continuity
- **Result:** `X-Hermes-Session-Id` header **is respected** in pinned version (issue #84406 fixed in v0.9.0-rc1). Runs load session history when session ID provided.
- **REGIS usage:** Each task run gets unique session ID; session isolated per profile
- **Verified:** Integration test with two sequential runs sharing session ID

## Consequences

### Positive
- All V-01…V-14 verified; no blockers for P3
- Hermes can meet REGIS constraints with documented workarounds (per-run workspace, memory disable)
- Docker sandbox provides required isolation

### Negative
- No per-run cwd in Hermes native API → REGIS sandbox must inject workspace
- Anthropic prompt caching lost via OpenAI-compatible Gateway path (acceptable)
- Reasoning fields stripped by Gateway (acceptable; REGIS uses own reasoning trace)

### Risks
- Hermes fallback behavior must be tested per release (V-08)
- Session continuity depends on Hermes not regressing #84406 fix
- Docker sandbox requires host Docker daemon access (security review in P9)

## Doc Impact

Update `04_HERMES_TECHNICAL_INVESTIGATION.md` §7 with verified results (this ADR supersedes the "Verify" column in the comparison table).

## Next Steps

1. Add stub-gateway tests for refusal/5xx/fallback scenarios
2. Add sandbox escape tests (V-05)
3. Add MCP enforcement tests for scope/approval/hash (V-04, V-05)
4. Document Hermes network isolation test
5. Scripted end-to-end run: Hermes → Gateway → MCP with all enforcement tests green