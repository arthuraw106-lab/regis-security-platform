# 17 — Skill and Tool Ecosystem

**Status:** DRAFT v0.1. **Depends on:** 04 (F5, F6, F7), 07, 09, 11, 20. Field-level schema for 07 Part 2 (skills). **Principles:** skills never gain privileges automatically; new or modified skills are validated, tested and human-approved before activation; enforcement happens in REGIS's MCP server, not in prompts.

## 1. Vocabulary
- **Tool:** an executable capability with a typed contract, invoked by an agent through REGIS MCP (e.g., `repo.read_file`, `knowledge.lookup`, `finding.propose`).
- **Skill:** a governed, versioned package that *provides* one or more tools (code + schemas + tests + metadata) and optionally *guidance* text for agents. REGIS skill ≠ Hermes skill (SKILL.md instruction document; 04 F5).
- **Built-in tools** ship with REGIS as first-party skills (`regis.core.*`), versioned and approved like any other.

## 2. Skill package format
```
skill.yaml            # manifest
src/…                 # implementation (Python module(s) implementing run(input, ctx))
schemas/input.json    # JSON Schema
schemas/output.json
tests/…               # unit + contract tests + golden cases
GUIDANCE.md           # optional: when/how an agent should use it (compiled to Hermes SKILL.md)
```
`skill.yaml` fields: `id` (reverse-DNS slug), `name`, `description`, `version` (semver), `owner`, `license`, `tools[]` (name, access `read|write`, input/output schema refs, `side_effects` description, `idempotent` bool, `timeout_s`, `max_output_bytes`), `permissions` (required platform permissions, e.g., `repo.read`, `knowledge.read`, `finding.propose`; **network: none by default**; any network need lists exact hosts routed via egress proxy), `dependencies` (other skills + version ranges; Python packages pinned by hash), `constraints` (memory/CPU/time limits, sandbox profile), `compat` (REGIS API version range, Hermes adapter version), `test_suite`, `data_classification_max`.
Forbidden in v1 (manifest validator rejects): `access: active`, shell/process spawning, filesystem access outside a per-call scratch dir, arbitrary network, loading remote code at runtime, credential access, writes to policy tables.

## 3. Registry tables
### `skill`
`id`, `org_id`, `slug text UNIQUE per org`, `name`, `description`, `owner_id`, `origin text CHECK IN ('first_party','org_authored','imported','agent_proposed')`, `status text CHECK IN ('active','disabled','retired')`, `active_version_id FK NULL`.
### `skill_version` (immutable)
`skill_id`, `version text`, `manifest jsonb`, `package_ref text` (object store), `package_sha256 bytea NOT NULL`, `sbom_ref`, `state text CHECK IN ('uploaded','validating','validation_failed','testing','test_failed','pending_approval','approved','active','deprecated','revoked')`, `validated_at`, `tested_at`, `approved_by`, `approved_at`, `signature jsonb NULL`. UNIQUE `(skill_id,version)`.
### `skill_tool` (denormalized from manifest for queries)
`skill_version_id`, `tool_name`, `access`, `input_schema jsonb`, `output_schema jsonb`, `side_effects text`, `idempotent bool`; unique `(skill_version_id,tool_name)`; global tool id = `{skill.slug}.{tool_name}`.
### `skill_test_run`
`skill_version_id`, `kind text CHECK IN ('unit','contract','golden','security','resource')`, `result text`, `report_ref`, `runner_env jsonb`, `started_at`, `ended_at`.
### `skill_approval`
`skill_version_id`, `requested_by`, `decision text CHECK IN ('approved','rejected')`, `decided_by`, `note`, `diff_summary jsonb` (permissions/schemas/dependencies delta vs previous active), `ts`. Approvals bound to `package_sha256`; any change = new version.
### `skill_dependency`
`skill_version_id`, `depends_on_skill_id`, `version_range`, `resolved_version_id NULL`.
### `skill_health`
`skill_version_id`, `window`, `calls`, `errors`, `timeouts`, `p95_ms`, `denied`, `last_error`; feeds monitoring/auto-disable.

## 4. Lifecycle and gates
```mermaid
stateDiagram-v2
  [*] --> uploaded
  uploaded --> validating
  validating --> validation_failed
  validating --> testing: manifest, schema, SAST, dependency scan, license ok
  testing --> test_failed
  testing --> pending_approval: all tests pass
  pending_approval --> approved: human with skill.approve (four-eyes if write tools or new permissions)
  pending_approval --> revoked: rejected
  approved --> active: activation (project/org enable)
  active --> deprecated: newer version active
  active --> revoked: health/security revocation
  deprecated --> active: rollback
```
**Validation:** manifest schema; permission diff vs previous version (any *increase* flagged and requires explicit approval); schema compatibility check (breaking changes need major version); static security scan (SAST on skill code, dependency vulnerabilities, license check, banned-API scan: subprocess, socket, eval, dynamic imports of remote code); package hash recorded.
**Tests:** unit/golden cases from the package; REGIS-supplied **security conformance suite** (path traversal attempts, oversized outputs, timeout handling, injection strings in inputs must not alter behavior, no network/FS escape inside the sandbox); resource limits verified.
**Approval:** human decides on a diff view (code diff + permission/schema delta + test report). Agent-proposed or Hermes-authored skills enter as `agent_proposed` and follow the same pipeline; they are never auto-installed (04 F5). 
**Activation scope:** org-level enable + per-project allowlist; agent versions reference tool ids and a version *policy* (`exact` or `compatible`); production plans pin exact skill versions at plan approval for reproducibility.
**Update/rollback:** activating a new version leaves the previous as `deprecated` (instantly re-activatable); revocation blocks execution immediately (tool token checks read current state with ≤ 5 s cache TTL).
**Dependency resolution:** deterministic resolver; conflicts fail validation; no transitive auto-upgrade; cyclic deps rejected.

## 5. Execution model and sandbox
- Skill code runs in **tool worker sandboxes**, separate from API/worker processes: container (or equivalent) with non-root user, read-only root FS, per-call tmpfs scratch, no network by default, CPU/memory/pids/time limits, output size cap, seccomp default; stronger runtime (gVisor-class) considered for skills processing untrusted parsers (verify in 04/05 D-13).
- **Invocation path:** `Hermes → MCP tool call → REGIS MCP server → policy chain → tool worker → result`.
- Skills receive a narrow `ctx` object (project id, attempt id, scoped storage handles, logger, `redact()`); they cannot import REGIS internals or open DB connections; data access goes through `ctx` APIs that enforce scope/project isolation.

## 6. MCP server enforcement chain (per call)
1. Authenticate per-attempt token (not revoked, not expired, bound to attempt/project).
2. Tool is in attempt's effective allowlist (agent ∩ project ∩ scope-permitted methods) and its skill version is `active` and not revoked.
3. Validate input against schema (strict) and size limits; canonicalize params.
4. **Scope check** for any target (asset/path/host reference) via `scope_service.check` — excluded assets win.
5. Access-level policy: `read` proceeds; `write` consults approval policy → if required, create/lookup `ApprovalRequest` bound to `operation_hash = H(tool, version, canonical params, target, scope_hash, attempt context)`; unapproved → return `pending_approval` (never executes).
6. Budget/rate checks (per-attempt max tool calls, per-tool rate).
7. Idempotency: natural key `(attempt_id, call_seq)`; replay returns stored result.
8. Execute in sandbox with timeout; capture result.
9. Validate output schema; apply `redact()`; truncate with explicit marker; label provenance/trust.
10. Persist `tool_invocation` + audit + event; return.
Denials at any step return structured, non-leaky errors and emit `tool.denied` with reason code.

## 7. Hermes adapter for skills
- **Compile step:** for each active tool in an attempt's allowlist, the REGIS MCP server advertises it over MCP (name ≤ 64 chars — Hermes/OpenAI-compatible function-name limits noted in doc 04 sources; use short stable aliases mapped to full ids).
- **Guidance:** optional `GUIDANCE.md` is delivered via the task layer of the prompt (or as a read-only generated SKILL.md in the profile image **only through the build pipeline**, never written by Hermes at runtime). 
- **Inventory check:** `/v1/skills`, `/v1/toolsets` must match the expected set; drift → instance marked unhealthy (doc 09 §5).
- **Mapping table** in docs: REGIS tool id ⇄ MCP name ⇄ Hermes-visible name.

## 8. Health monitoring
Per skill version: call volume, error/timeout rate, p95 latency, denial counts, output-size truncations; thresholds auto-disable (circuit breaker) a skill version after sustained failure and notify owners; security anomalies (e.g., repeated schema-injection attempts) raise alerts.

## 9. Built-in tool catalogue (v1, all `read` unless noted)
`repo.list_files`, `repo.read_file`, `repo.search` (scope + snapshot-bound); `asset.get_metadata`; `knowledge.lookup`, `knowledge.graph_neighbors`; `vuln.lookup` (curated references); `sbom.query_components`; `analyzer.run_static` (runs deterministic analyzers parse-only; returns observations); `memory.query`; `finding.propose` (**write-class: creates `ai_proposed` only**), `memory.propose` (**write-class: candidate only**), `evidence.attach` (write-class: to own proposed finding), `report.draft_section` (write-class: draft only). No network, shell, filesystem-write, credential, or policy tools exist.

## 10. Acceptance criteria (excerpt)
- A skill version whose manifest adds a permission is blocked from activation without explicit approval showing the permission diff.
- Changing one byte of an approved package invalidates its hash and prevents activation.
- A tool call for an excluded asset is denied at step 4 regardless of agent instructions.
- Revoking a skill version stops new calls within 5 s and in-flight calls are cancelled at their timeout.
- A tool call with changed parameters after approval creates a new `operation_hash` and a new approval request.
- Skill sandbox test: attempts to read `/etc`, open a socket, or spawn a process fail and are recorded.
