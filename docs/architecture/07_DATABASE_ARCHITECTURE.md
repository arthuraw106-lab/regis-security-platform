# 07 — Database Architecture

**Status:** DRAFT v0.2 — **PART 1 + PART 2 (consolidated index and remaining tables).** This part fully specifies identity, projects/scope, agents, providers, orchestration/execution, approvals, usage and audit. **Part 2 (pending)** will add knowledge/dictionary, embeddings, findings/evidence, memory, skills, reports — their detailed field lists will be written in docs 13–17 and merged here.

**Conventions:** PK `id uuid` (UUIDv7). All timestamps `timestamptz` UTC. Every tenant table has `org_id uuid NOT NULL`; project-scoped tables also `project_id uuid NOT NULL`. `created_at`, `updated_at` default `now()`. Soft delete only where stated (`deleted_at`). Enums implemented as `text` + `CHECK` (easier migrations than PG enums). JSON columns are `jsonb` with schema validated in the application. Composite FKs include `org_id`/`project_id` where needed so a child cannot reference a parent in another project.

## 1. ER overview

```mermaid
erDiagram
  organization ||--o{ membership : has
  user ||--o{ membership : has
  organization ||--o{ project : owns
  project ||--o{ project_member : has
  project ||--o{ project_scope : defines
  project_scope ||--o{ scope_asset : lists
  project ||--o{ asset : registers
  organization ||--o{ agent_definition : owns
  agent_definition ||--o{ agent_version : versions
  model_provider ||--o{ model : offers
  model_provider ||--o{ provider_credential : uses
  project ||--o{ task : contains
  task ||--o{ task_run : executes
  task_run ||--o{ execution_plan : plans
  execution_plan ||--o{ execution_node : contains
  execution_node ||--o{ node_attempt : tries
  node_attempt ||--o{ tool_invocation : calls
  node_attempt ||--o{ approval_request : needs
  task_run ||--o{ agent_session : uses
  project ||--o{ execution_event : logs
  node_attempt ||--o{ usage_record : consumes
```

## 2. Identity and access

### `organization`
Purpose: tenant root. | `name text NOT NULL`, `slug text UNIQUE NOT NULL`, `settings jsonb NOT NULL DEFAULT '{}'`, `status text CHECK IN ('active','suspended')`. Index: unique `slug`. Retention: kept; deletion = admin-confirmed purge job.

### `user`
`id`, `email citext UNIQUE NOT NULL`, `display_name text NOT NULL`, `password_hash text NULL` (Argon2id; NULL for OIDC-only), `mfa_totp_secret_enc bytea NULL`, `locale text DEFAULT 'en' CHECK IN ('en','fa')`, `status text CHECK IN ('active','locked','disabled')`, `failed_logins int DEFAULT 0`, `locked_until timestamptz NULL`, `last_login_at`. Security: secrets encrypted with app key; never returned by API; `email` normalized lowercase.

### `membership`
`org_id FK→organization`, `user_id FK→user`, `role text CHECK IN ('org_owner','org_admin','security_lead','analyst','reviewer','viewer')`, PK `(org_id,user_id)`. Index `(user_id)`.

### `role_permission` (static seed + overridable)
`role text`, `permission text` (e.g., `project.create`, `task.run`, `approval.decide`, `knowledge.review`, `skill.approve`, `provider.manage`, `audit.read`), PK `(role, permission)`. Permissions are checked in `iam.policy`; table drives UI and tests.

### `session` (server-side)
`id uuid`, `user_id`, `token_hash bytea UNIQUE` (SHA-256 of random 256-bit token), `created_at`, `expires_at`, `last_seen_at`, `ip inet`, `user_agent text`, `mfa_verified bool`. Index `(user_id)`, `(expires_at)`. Retention: purge expired daily.

### `api_key`
`id`, `org_id`, `user_id`, `name`, `prefix text` (first 8 chars, shown), `key_hash bytea UNIQUE`, `scopes text[]`, `expires_at`, `last_used_at`, `revoked_at`. Key shown once at creation.

## 3. Projects and scope

### `project`
`org_id`, `name text NOT NULL`, `slug text NOT NULL`, `description text`, `owner_id FK→user`, `security_objectives jsonb`, `status text CHECK IN ('active','archived')`, `exec_limits jsonb` (e.g., `{"max_parallel_nodes":5,"monthly_budget_usd":50}`), `approval_policy_id FK`. UNIQUE `(org_id,slug)`. Index `(org_id,status)`.

### `project_member`
`project_id`, `user_id`, `role text CHECK IN ('project_owner','lead','analyst','reviewer','viewer')`, PK `(project_id,user_id)`. A user must also be an org member (enforced by FK on `(org_id,user_id)`).

### `asset`
`project_id`, `kind text CHECK IN ('git_repository','archive_upload','sbom','config_bundle','document','url_reference','cloud_account_ref','host_ref')`, `name`, `locator text` (URL/path/identifier), `metadata jsonb`, `content_sha256 bytea NULL`, `storage_key text NULL` (evidence store), `status text CHECK IN ('registered','validated','rejected','removed')`. Constraint: `url_reference|host_ref|cloud_account_ref` assets are **reference-only in v1** (no active contact). Index `(project_id,kind)`.

### `project_scope`
`project_id`, `version int NOT NULL`, `assessment_type text CHECK IN ('code_review','config_review','dependency_sca','sbom_review','threat_model','architecture_review','incident_analysis_defensive','doc_analysis','lab_simulation')`, `permitted_methods text[] NOT NULL`, `restrictions text`, `valid_from timestamptz`, `valid_until timestamptz NOT NULL`, `owner_id FK→user`, `approval_state text CHECK IN ('draft','pending','approved','revoked','expired')`, `approved_by`, `approved_at`, `scope_hash bytea` (hash of canonical content). UNIQUE `(project_id,version)`. **Immutable once approved** (trigger rejects UPDATE of content columns); changes = new version. Execution checks `approval_state='approved' AND now() BETWEEN valid_from AND valid_until`.

### `scope_asset`
`scope_id FK`, `asset_id FK`, `inclusion text CHECK IN ('authorized','excluded')`, PK `(scope_id,asset_id)`. Exclusion wins over inclusion on conflict (enforced in service + test).

## 4. Providers and agents

### `model_provider`
`org_id`, `kind text CHECK IN ('openai','anthropic','gemini','openai_compatible','custom')`, `name`, `base_url text NULL`, `status`, `health jsonb`, `rate_limits jsonb`, `settings jsonb`. UNIQUE `(org_id,name)`.

### `provider_credential`
`provider_id FK`, `label`, `secret_enc bytea NOT NULL` (envelope-encrypted), `dek_wrapped bytea NOT NULL`, `key_version int`, `last4 text`, `created_by`, `rotated_at`, `revoked_at`. API never returns `secret_enc`. Audit every read by the Gateway (as access events, not content).

### `model`
`provider_id`, `model_key text NOT NULL` (provider's id), `display_name`, `capabilities jsonb` (`tools`, `vision`, `json_schema`, `streaming`, `reasoning`), `context_window int`, `max_output int`, `price_input_per_mtok numeric(12,6)`, `price_output_per_mtok numeric(12,6)`, `price_cached_per_mtok numeric(12,6) NULL`, `price_as_of date`, `status text CHECK IN ('active','deprecated','disabled')`. UNIQUE `(provider_id,model_key)`. Prices are manually maintained metadata and labelled estimates.

### `agent_definition`
`org_id`, `key text` (stable slug), `name`, `purpose text`, `created_by`, `archived_at`. UNIQUE `(org_id,key)`.

### `agent_version` (immutable)
`agent_id`, `version int`, `system_config jsonb` (role prompt layers, never contains secrets), `model_id FK`, `fallback_policy jsonb` (**explicit, human-approved fallbacks only**; default none), `allowed_tools text[]` (REGIS skill/tool ids), `memory_policy jsonb`, `context_policy jsonb`, `limits jsonb`, `input_schema jsonb`, `output_schema jsonb`, `error_policy jsonb`, `eval_policy jsonb`, `status text CHECK IN ('draft','approved','retired')`, `approved_by`, `approved_at`. UNIQUE `(agent_id,version)`. Content columns immutable after `approved`.

## 5. Orchestration and execution

### `task`
`project_id`, `title`, `description`, `kind text`, `inputs jsonb`, `constraints jsonb`, `created_by`, `priority smallint DEFAULT 50 CHECK 0..100`, `requested_agents int NULL`, `execution_mode text CHECK IN ('auto','sequential','parallel','dag','hybrid')`. Index `(project_id,created_at DESC)`.

### `task_run`
`project_id`, `task_id`, `run_no int`, `state text` (§11-2.1 states), `scope_id FK→project_scope` (the **scope version pinned at start**), `budget jsonb`, `limits jsonb`, `current_plan_id`, `started_at`, `ended_at`, `cancel_requested_at`, `pause_requested_at`, `final_result_id NULL`, `error jsonb NULL`, `row_version int`. UNIQUE `(task_id,run_no)`. Index `(project_id,state)`, partial index on non-terminal states.

### `execution_plan`
`task_run_id`, `version int`, `created_by_kind text CHECK IN ('planner_agent','human','system')`, `graph jsonb NOT NULL` (validated DAG), `plan_hash bytea`, `approval_state text CHECK IN ('not_required','pending','approved','rejected')`, `approved_by`, `approved_at`. UNIQUE `(task_run_id,version)`. Immutable after approval.

### `execution_node`
`project_id`, `plan_id`, `task_run_id`, `node_key text`, `kind text CHECK IN ('agent_step','tool_step','verification','aggregation','approval_gate','human_input')`, `agent_version_id NULL`, `spec jsonb`, `state text`, `priority`, `queued_at`, `lease_owner text NULL`, `lease_expires_at timestamptz NULL`, `attempt_count int DEFAULT 0`, `output jsonb NULL`, `output_valid bool NULL`, `row_version int`. UNIQUE `(plan_id,node_key)`. **Hot index:** partial `(priority DESC, queued_at) WHERE state='queued'`. Index `(task_run_id,state)`.

### `node_dependency`
`plan_id`, `node_id`, `depends_on_node_id`, `edge_kind text CHECK IN ('required','optional')`, PK `(node_id,depends_on_node_id)`; CHECK `node_id <> depends_on_node_id`; acyclicity validated in service at plan creation.

### `agent_session`
`project_id`, `task_run_id`, `agent_version_id`, `hermes_session_id text NULL`, `state`, `context_snapshot_ref text NULL` (object storage), `token_count int`. UNIQUE `(task_run_id,agent_version_id,node_id)` as applicable.

### `node_attempt`
`project_id`, `node_id`, `attempt_no int`, `state text` (§11-2.3), `idempotency_key text UNIQUE NOT NULL`, `hermes_run_id text NULL`, `runtime_instance text` (which Hermes container/profile), `requested_model_id`, `served_provider text NULL`, `served_model text NULL`, `policy_violation bool DEFAULT false` (requested≠served), `started_at`, `ended_at`, `error_class text NULL`, `error jsonb NULL`, `resume_of_attempt_id NULL`, `mcp_token_hash bytea NULL`, `mcp_token_expires_at`. UNIQUE `(node_id,attempt_no)`.

### `tool_invocation`
`project_id`, `attempt_id`, `call_seq int`, `tool_id text`, `tool_version text`, `access text CHECK IN ('read','write')` (no `active` in v1), `params jsonb` (redacted), `params_hash bytea`, `scope_check jsonb` (decision + scope hash), `approval_id NULL`, `result_ref text NULL`, `result_preview text` (redacted, ≤2 KB), `state text CHECK IN ('requested','denied','pending_approval','running','succeeded','failed')`, `duration_ms`. UNIQUE `(attempt_id,call_seq)` — the natural idempotency key.

### `approval_request`
`project_id`, `attempt_id NULL`, `plan_id NULL`, `kind text CHECK IN ('plan','tool_operation','scope','knowledge_update','skill_change','report_release','runtime_native')`, `operation jsonb` (canonical: tool, params, target, scope hash, agent version, context hash), `operation_hash bytea NOT NULL`, `requested_by_kind`, `state text`, `decided_by`, `decided_at`, `decision_note text`, `expires_at`, `superseded_by NULL`. Index `(project_id,state)`, `(operation_hash)`. An approval is consumable **once** (`consumed_at`) unless policy marks it reusable within TTL.

### `execution_event` (append-only)
`project_id`, `seq bigint` (per-project, gap-tolerant, unique), `event_id uuid UNIQUE`, `type text`, `task_run_id NULL`, `node_id NULL`, `attempt_id NULL`, `correlation_id`, `data jsonb`, `source text`, `source_event_id text NULL`, `ts`. UNIQUE `(project_id,seq)`, UNIQUE `(source,source_event_id) WHERE source_event_id IS NOT NULL`. Partitioned by month; retention configurable (default 180 days hot, then archive).

### `outbox`
`id bigserial`, `event_id`, `topic`, `payload jsonb`, `created_at`, `published_at NULL`, `attempts int`. Partial index `WHERE published_at IS NULL`. Purge published rows after 7 days.

### `project_exec_counters`
`project_id PK`, `running int`, `max_parallel_nodes int`, updated in the claim transaction; reconciled by the reaper to repair drift.

## 6. Usage and audit

### `usage_record`
`project_id`, `attempt_id NULL`, `agent_version_id`, `model_id`, `provider_id`, `input_tokens bigint`, `output_tokens bigint`, `cached_tokens bigint`, `cost_estimate_usd numeric(14,6)`, `source text CHECK IN ('gateway','runtime_reported')`, `request_id`, `ts`. Index `(project_id,ts)`, `(model_id,ts)`. Monthly partitions.

### `audit_event` (append-only, tamper-evident)
`org_id`, `project_id NULL`, `seq bigint`, `actor_kind text CHECK IN ('user','agent','system','api_key')`, `actor_id`, `action text`, `target_kind`, `target_id`, `outcome text CHECK IN ('success','denied','error')`, `details jsonb` (redacted), `ip inet NULL`, `ts`, `prev_hash bytea`, `entry_hash bytea` (hash chain per org). DB role has INSERT/SELECT only (no UPDATE/DELETE); periodic hash-chain verification job; export to WORM/object storage nightly. Retention: ≥ 1 year hot (configurable, Q-09).

## 7. Isolation, integrity, concurrency
- **Application-layer:** a `ProjectContext` required by every repository method; queries without it fail at import-time lint and at runtime.
- **Database-layer defense:** composite FKs carrying `project_id`; evaluate **Row-Level Security** keyed on `current_setting('regis.project_ids')` set per transaction via `SET LOCAL` (only if compatible with the pooling mode — spike R-09). Tests must prove cross-project reads fail *with RLS disabled in the app layer* and *with the app layer bypassed in a raw-SQL test role*.
- **Transactions:** claim/attempt creation, state transitions + event + outbox, approval decision + consumption are each **one transaction**. Isolation level READ COMMITTED with compare-and-swap on `state`/`row_version`; `SERIALIZABLE` only for budget reservation if drift tests fail.
- **Connections:** API pool and worker pool sized from `max_connections` budget (§doc 23); PgBouncer in transaction mode only if RLS strategy permits.
- **Migrations:** Alembic, forward-only in production, each migration tested upgrade→downgrade→upgrade on a populated fixture; expand/contract pattern for breaking changes; separate migration DB role.
- **Backup/restore:** nightly `pg_dump` plus WAL archiving (PITR) to off-host storage, encrypted; quarterly restore drill with row-count and hash-chain verification; evidence volume backed up with checksums.

## 8. Part 2 — Consolidated table index (authoritative field lists live in the referenced documents)

To avoid duplicating field-level definitions (and risking inconsistency), Part 2 tables are specified in the domain documents below and are **normative parts of this schema**. The coding agent creates all of them in Alembic migrations following the conventions in §0 (UUIDv7, `org_id`/`project_id`, `timestamptz`, text+CHECK enums, jsonb).

| Table(s) | Normative definition | Notes |
|---|---|---|
| `knowledge_source`, `knowledge_concept`, `concept_term`, `concept_version`, `concept_relationship`, `concept_reference`, `concept_tag`, `review_task`, `knowledge_flag` | doc 13 §2 | Org-level shared knowledge; FTS/trigram indexes on `text_normalized` |
| `embedding` | doc 14 §2b | pgvector; per-model dimension; project filter before ranking |
| `finding`, `finding_version`, `finding_reference`, `evidence`, `finding_link`, `vulnerability_reference`, `finding_task_link` | doc 15 §2 | `finding.seq` unique per project; evidence immutable |
| `memory_record`, `memory_version`, `memory_access_log` | doc 16 §3 | layer/owner CHECK constraints |
| `skill`, `skill_version`, `skill_tool`, `skill_test_run`, `skill_approval`, `skill_dependency`, `skill_health` | doc 17 §3 | approvals bound to `package_sha256` |
| `diagnostic_report`, `diagnostic_hypothesis`, `error_occurrence` | doc 18 §4 | DB CHECK prevents AI-confirmed hypotheses |
| `report`, `report_section`, `notification`, `assessment`, `assessment_stage_log`, `posture_snapshot` | §9 below | defined here |

**Additional changes to Part 1 tables required by other documents**
- `asset.kind` CHECK adds `'lab_environment'` (V2; doc 12 §6) — column constraint must be added via expand migration when V2 starts; until then the value is not accepted.
- `agent_version`: add `permission_class text NOT NULL CHECK IN ('pc-read-knowledge','pc-read-project','pc-propose')` (doc 09 §5).
- `node_attempt`: add `context_manifest jsonb` (doc 09 §6, 16 §7) and `debug_capture_ref text NULL` (doc 18).
- `execution_node.kind` includes `'approval_gate'`, `'human_input'` (doc 11 §3) — already listed.
- `approval_request.kind` adds `'model_override'` (doc 10 §6) and `'finding_status'`.
- `project`: add `provider_allowlist uuid[] NULL` and `data_classification text` (docs 19 I3, 28 Q-12).
- `tool_invocation.access` remains `read|write` only; no `active` (doc 17 §2).

## 9. Part 2 — tables defined in this document

### `assessment`
`id`, `org_id`, `project_id`, `scope_id FK→project_scope` (pinned version), `template text CHECK IN ('code_review','config_review','dependency_sca','sbom_review','threat_model','architecture_review','incident_analysis_defensive','doc_analysis','lab_simulation')`, `title`, `stage text CHECK IN ('created','scope_defined','assets_registered','inputs_validated','planning','plan_review','analysis','evidence_collection','normalization','verification','risk_classification','remediation_planning','approval','reporting','closed','cancelled')`, `stage_entered_at`, `owner_id`, `task_id NULL`, `closed_at`, `row_version`. Index `(project_id,stage)`. Stage transitions only via service guards (doc 12 §3); every transition writes `assessment_stage_log`.
### `assessment_stage_log`
`assessment_id`, `from_stage`, `to_stage`, `actor_kind/id`, `guard_results jsonb`, `ts`. Append-only.
### `report`
`id`, `org_id`, `project_id`, `assessment_id NULL`, `title`, `template text`, `state text CHECK IN ('draft','in_review','approved','released','withdrawn')`, `language text CHECK IN ('en','fa')`, `finding_selection jsonb` (ids + `include_unreviewed bool`), `current_version int`, `released_at`, `released_by`, `approval_id NULL`, `export_refs jsonb`, `row_version`. Release requires approved `ApprovalRequest(kind=report_release)`.
### `report_section`
`report_id`, `version_no`, `position int`, `kind text CHECK IN ('executive_summary','scope','methodology','findings','remediation','limitations','appendix','custom')`, `body_markdown text` (sanitized on render), `generated_by_kind text CHECK IN ('human','agent')`, `reviewed_by NULL`. UNIQUE `(report_id,version_no,position)`. The mandatory `limitations` section states scope, methods, coverage and the inherent possibility of undetected issues (doc 19 AI3).
### `notification`
`id`, `org_id`, `user_id`, `project_id NULL`, `kind text`, `title`, `body`, `link text`, `severity text CHECK IN ('info','warning','critical')`, `read_at NULL`, `created_at`, `dedupe_key text`. UNIQUE `(user_id,dedupe_key)` where not null. Retention 90 days.
### `posture_snapshot`
`project_id`, `taken_at`, `metrics jsonb` (open by severity/status, MTTR, coverage, control status), immutable. Index `(project_id,taken_at DESC)`.

## 10. Index and retention summary (cross-cutting)
- Hot partial indexes: `execution_node(priority DESC,queued_at) WHERE state='queued'`; `outbox WHERE published_at IS NULL`; `memory_record(expires_at) WHERE state='active'`; `approval_request(project_id,state) WHERE state='pending'`.
- Text search: GIN on `concept_term.text_normalized` (trigram) and `tsvector` columns for concept/finding/memory text; vector ANN per doc 14.
- Partitioning: `execution_event`, `usage_record`, `audit_event` monthly; retention jobs create/detach partitions.
- Retention defaults (configurable, Q-09): events 180 d hot; attempt snapshots 30 d; notifications 90 d; audit ≥ 1 y hot + archive; evidence per project; memory per layer (doc 16 §2).
- Security: tables holding secrets (`provider_credential`, `user.mfa_totp_secret_enc`) accessible only to specific DB roles/services; no table stores plaintext secrets.
