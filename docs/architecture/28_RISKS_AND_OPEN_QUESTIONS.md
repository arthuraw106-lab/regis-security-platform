# 28 — Risks and Open Questions

**Status:** DRAFT v0.1. Consolidates registers from doc 00 and the other documents. Convention: a **recommended default** is stated for every open question so work can proceed; "Owner input" = a person must decide, otherwise the default stands and is recorded in an ADR.

## 1. Assumptions register (consolidated)
| ID | Assumption | If wrong | Status |
|---|---|---|---|
| A-01 | Hermes = Nous Research **Hermes Agent** | runtime layer replaced (adapter boundary limits blast radius) | needs confirmation (Q-01) |
| A-02 | English docs; Persian as content and UI locale | localization scope | default |
| A-03 | Multi-org schema, single-org deployment initially | RLS/quotas priority | default |
| A-04 | Static/read-only analysis; no execution of analyzed code | sandbox design | dictated by brief |
| A-05 | External-API inference only; no GPU | capacity | dictated by brief |
| A-06 | Hermes in private, locked-down containers | security model | required |
| A-07 | REGIS LLM Gateway fronts all provider calls incl. Hermes | policy enforcement | provisional (V-07) |
| A-08 | Hermes memory/skill-authoring/fallback disabled or contained | governance | provisional (V-04, V-08) |
| A-09 | One VPS ≈ 8 vCPU/32 GB/400 GB NVMe as planning baseline | capacity | unmeasured (V-09) |
| A-10 | UUIDv7 library/support available in chosen stack (or generated in app) | ID strategy | verify |
| A-11 | PostgreSQL FTS + trigram + vector adequate for Persian initially | search quality | evaluate (doc 14 §6) |
| A-12 | Providers offer an enterprise/data-handling mode acceptable to users | privacy posture | verify (TM-01) |

## 2. Open questions
| ID | Question | Impact | Recommended default | Owner input |
|---|---|---|---|---|
| Q-01 | Confirm Hermes = Hermes Agent (NousResearch) | runtime | A-01 | **Yes** |
| Q-02 | Existing repo/workspace and installed Hermes version? | pin, adapter | pin latest stable after V-01 | **Yes** |
| Q-03 | Day-one providers (OpenAI/Anthropic/Gemini/compat)? | gateway scope | compat + Anthropic at MVP; OpenAI next; Gemini V1 | Yes |
| Q-04 | Scale: users, concurrent runs, projects, KB size? | sizing | A-CAP in doc 23 | Yes |
| Q-05 | Multi-tenant SaaS vs private deployment? | isolation rigor | A-03 | Yes |
| Q-06 | Knowledge sources + licensing/redistribution constraints | ingestion | identifiers+metadata+links; full text only if licensed | Yes |
| Q-07 | WebSocket vs SSE | transport | WebSocket with seq replay | Preference |
| Q-08 | Who reviews dictionary entries (technical + Persian linguistic)? | review roles | two reviewer roles | Yes |
| Q-09 | Retention for audit/findings/evidence/logs; legal/regulatory constraints? | storage, privacy | audit 1 y hot + archive; evidence per project | Yes |
| Q-10 | Team size/velocity for schedule estimates | calendar | provide relative sizing only | Yes |
| Q-11 | Acceptable use / abuse policy for platform users (who may be onboarded)? | legal, risk | invite-only; terms require authorized targets | **Yes (legal)** |
| Q-12 | Customer data classification and which providers are allowed for which data | privacy | per-project provider allowlist | Yes |
| Q-13 | Should REGIS support self-hosted/local models later (LT)? | gateway abstraction | keep OpenAI-compatible adapter generic | No |
| Q-14 | Preferred analyzers/rule sets and license tolerance (R-12-01) | engine | choose permissive-license, offline-capable tools | Yes |
| Q-15 | Branding/visual identity assets (logo, palette preferences) | UI | derive from tokens in doc 21 | Preference |
| Q-16 | RLS adoption | isolation depth | spike (TM-02); default app-layer + composite FKs | No |
| Q-17 | Sandbox strength (container vs gVisor-class) | escape risk | container baseline, evaluate stronger for parsers/skills (TM-03) | Risk acceptance |
| Q-18 | Embedding model/provider and dimension | retrieval quality/cost | evaluate 2 candidates in P6 | No |

## 3. Risk register (consolidated, top items)
Severity: C/H/M/L (initial qualitative).
| ID | Risk | Sev | Mitigation | Owner/Doc |
|---|---|---|---|---|
| R-01 | Hermes API churn/breaking changes | H | pin + contract tests + adapter | 04 |
| R-02 | Hermes API server power (terminal-level) | C | private net, per-profile key, minimal toolsets, conformance | 04, 20 |
| R-03 | Hermes self-learning memory/skills bypass governance | H | disable/contain; REGIS-owned | 04, 16, 17 |
| R-04 | Hermes provider fallback violates no-retry rule | H | gateway + disable + mismatch detection | 04, 10 |
| R-05 | No exactly-once run guarantee | H | idempotency + reconcile-before-retry | 11 |
| R-06 | Per-run workspace isolation unproven | H | no file tools; MCP file access; per-project instances | 04, 09 |
| R-07 | Persian search quality | M | normalization+trigram+vector; eval | 13, 14 |
| R-08 | Single-VPS capacity | M | caps, backpressure, load test | 23 |
| R-09 | RLS vs pooling incompatibility | M | spike; fallback to app-layer + composite FKs | 07 |
| R-10 | LLM false negatives create false assurance | H | explicit report limitations, coverage metrics, deterministic analyzers | 12, 19 |
| R-11 | Hallucinated findings/references | M | evidence rule, resolvable refs, verification, human review | 12, 15 |
| R-12 | Prompt injection degrades analysis quality | M | quarantine, verification, eval corpus | 20 |
| R-13 | Provider data retention/training exposure | H | allowlists, verification (TM-01), minimal context | 19 |
| R-14 | Knowledge licensing violations | M | license field, no full text when restricted | 13 |
| R-15 | Skill/supply-chain compromise | H | pipeline, pinning, scanning, sandbox | 17, 20 |
| R-16 | Cost overruns from agent loops | M | budgets, loop detection, alerts | 11, 24 |
| R-17 | Scope creep: placeholder implementations declared complete | H | ledger honesty rules, acceptance gates | 25, 27, 30 |
| R-18 | Cross-document inconsistency as docs evolve | M | consistency audit (AC-DOC-01), ADR discipline | 00 |
| R-19 | Misuse of platform for offensive purposes | M | no offensive tooling, scope enforcement, audit, use policy | 12, 19 |
| R-20 | Realtime hot-project sequence contention | L | monitor; alternative (R-22-01) | 22 |
| R-21 | Embedding/ANN index memory growth | M | estimate before build; partitioning; dedicated store trigger | 14 |
| R-22 | Single-point-of-failure (one VPS) | M | backups, runbooks, P3 path; communicate SLO limits | 23 |
| R-23 | Team skill gaps (Persian linguistics, security review) | M | reviewer roles, external review budget | 02 |

## 4. Unverified-claims register (must be resolved before dependent coding)
Hermes: V-01…V-14 (doc 04). Providers: VP-01…VP-04 (doc 10). Technologies: versions/EOL, pgvector index types/limits, queue library maintenance, Redis distribution/licensing posture, React Flow/graph-library licenses, Persian NLP options, CVSS library choice and versions, SBOM format versions (doc 05 verification debt, doc 12, 15). Analyzer tools (R-12-01). Provider data-handling (TM-01). Each must be converted to a verified fact with a source link in `docs/decisions/` or `docs/providers/`.

## 5. Known documentation gaps (to close in consistency audit)
- Doc 07 Part 2: merge field specs from docs 13–17 into a single consolidated schema (see doc 07 §8 mapping) and add `lab_environment` asset kind, `finding_*`, `memory_*`, `skill_*`, `knowledge_*`, `embedding`, `report`, `notification`, `diagnostic_*` tables.
- Doc 08: ◐ endpoint field schemas for knowledge/findings/memory/skills/reports to be generated once tables are merged.
- Report architecture (templates, rendering, redaction, release flow) needs its own section/doc (proposed: `31_REPORTING_ARCHITECTURE.md`).
- Notification channels/policies (doc 03 module) need a short spec (proposed: `32_NOTIFICATIONS_AND_USAGE_BUDGETS.md`).
- Threat model (19) vs controls (20) reconciliation and per-threat test mapping table.
