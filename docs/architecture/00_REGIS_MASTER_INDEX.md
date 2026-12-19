# 00 — REGIS Master Index

**Mode:** ARCHITECTURE AND SPECIFICATION (no application code is written).
**Last updated:** 2026-12-01. **Overall progress:** Phase 1 (Discovery) substantially done for Hermes; technology verification partially done; Phases 2–7 not started.

> Honest summary: 2 of 31 required documents have real content (04, 05) plus this index. The remaining 28 are PENDING. Nothing below claims otherwise.

---

## 1. Document status ledger

| # | File | Status | Notes |
|---|---|---|---|
| 00 | `00_REGIS_MASTER_INDEX.md` | IN PROGRESS | This file; also holds interim registers (§3–§5) until doc 28/29 exist |
| 01 | `01_PRODUCT_VISION_AND_STRATEGY.md` | PENDING | |
| 02 | `02_PRODUCT_REQUIREMENTS.md` | PENDING | Personas, user stories, MVP/V1/V2 split |
| 03 | `03_SYSTEM_ARCHITECTURE.md` | PENDING | Next priority; depends on Q-01…Q-05 |
| 04 | `04_HERMES_TECHNICAL_INVESTIGATION.md` | DRAFT v0.1 | Evidence-graded; 14 verification items open |
| 05 | `05_TECHNOLOGY_SELECTION_AND_DECISIONS.md` | DRAFT v0.1 | Versions unverified |
| 06 | `06_REPOSITORY_ARCHITECTURE.md` | PENDING | |
| 07 | `07_DATABASE_ARCHITECTURE.md` | PENDING | Field-level specs required |
| 08 | `08_API_SPECIFICATION.md` | PENDING | |
| 09 | `09_AGENT_SYSTEM_ARCHITECTURE.md` | PENDING | |
| 10 | `10_MULTI_MODEL_PROVIDER_ARCHITECTURE.md` | PENDING | Includes REGIS LLM Gateway + refusal handling |
| 11 | `11_ORCHESTRATION_AND_EXECUTION_ENGINE.md` | PENDING | State machines, leases, outbox |
| 12 | `12_CYBERSECURITY_INTELLIGENCE_ENGINE.md` | PENDING | |
| 13 | `13_CYBERSECURITY_DICTIONARY_ARCHITECTURE.md` | PENDING | |
| 14 | `14_KNOWLEDGE_GRAPH_AND_RAG_ARCHITECTURE.md` | PENDING | |
| 15 | `15_FINDINGS_AND_VULNERABILITY_MANAGEMENT.md` | PENDING | |
| 16 | `16_MEMORY_AND_CONTEXT_ARCHITECTURE.md` | PENDING | Must reconcile with Hermes memory (doc 04 F3) |
| 17 | `17_SKILL_AND_TOOL_ECOSYSTEM.md` | PENDING | Must follow doc 04 F5/F6 |
| 18 | `18_DEBUGGING_AND_DIAGNOSTICS_ENGINE.md` | PENDING | |
| 19 | `19_SECURITY_THREAT_MODEL.md` | PENDING | |
| 20 | `20_APPLICATION_SECURITY_SPECIFICATION.md` | PENDING | |
| 21 | `21_FRONTEND_AND_UX_SPECIFICATION.md` | PENDING | |
| 22 | `22_REALTIME_EVENT_ARCHITECTURE.md` | PENDING | Depends on Q-07 |
| 23 | `23_INFRASTRUCTURE_AND_DEPLOYMENT.md` | PENDING | |
| 24 | `24_OBSERVABILITY_AND_OPERATIONS.md` | PENDING | |
| 25 | `25_TESTING_AND_QUALITY_STRATEGY.md` | PENDING | |
| 26 | `26_IMPLEMENTATION_ROADMAP.md` | PENDING | |
| 27 | `27_ACCEPTANCE_CRITERIA.md` | PENDING | |
| 28 | `28_RISKS_AND_OPEN_QUESTIONS.md` | PENDING | Interim content in §4–§5 below |
| 29 | `29_GLOSSARY.md` | PENDING | |
| 30 | `30_REGIS_ULTIMATE_CODING_AGENT_PROMPT.md` | PENDING | Written last (Phase 6) |

## 2. Process phase tracker

| Phase | State |
|---|---|
| 1 Discovery | Hermes: mostly done at documentation level (no runtime test). Technology versions: NOT done. Workspace inspection: NOT possible from this session. |
| 2 Requirements analysis | Not started |
| 3 Architecture design | Not started (preliminary integration design in doc 04 §6) |
| 4 Technical specifications | Not started |
| 5 Cross-document validation | Not started |
| 6 Coding-agent prompt | Not started |
| 7 Final audit | Not started |

## 3. Assumptions register

| ID | Assumption | Impact if wrong | Status |
|---|---|---|---|
| A-01 | "Hermes" = Nous Research **Hermes Agent** (`NousResearch/hermes-agent`), not the Hermes LLMs | Entire runtime layer changes | Needs owner confirmation (Q-01) |
| A-02 | Documentation language is English; Persian appears as dictionary content and UI localization | Doc/localization scope | Default, low risk |
| A-03 | Data model is multi-organization capable; initial deployment serves one organization | Schema keying (`org_id` everywhere) | Conservative default |
| A-04 | Initial analysis is static only (source, config, dependencies, SBOM, docs); no execution of analyzed code | Sandbox and scope design | Dictated by brief §8 |
| A-05 | All model inference through external APIs; no GPU | Capacity planning | Dictated by brief |
| A-06 | Hermes is deployed as private, locked-down containers reachable only by REGIS workers | Security model | Required by doc 04 F9 |
| A-07 | The REGIS LLM Gateway (OpenAI-compatible facade) fronts all provider calls, including Hermes' | Provider policy enforcement | Provisional on V-07 |
| A-08 | Hermes-native memory and skill self-authoring are disabled/contained for REGIS profiles | Memory/skill governance | Provisional on V-04 |

## 4. Open questions (interim; will move to doc 28)

| ID | Question | Architectural impact | Recommendation | Owner input? |
|---|---|---|---|---|
| Q-01 | Confirm Hermes = Hermes Agent (NousResearch). | Runtime layer | Proceed with A-01 | **Yes** |
| Q-02 | Is there an existing repo/workspace and an installed Hermes? Which version? | Pin, adapter details | Pin latest stable after V-01 | **Yes** (I could not inspect your workspace) |
| Q-03 | Which providers are required on day one (OpenAI, Anthropic, Gemini, compat)? | Gateway scope | All four behind one adapter interface; Gemini via gateway | Yes |
| Q-04 | Expected scale: users, concurrent agents, projects, knowledge-base size? | VPS sizing, queue choice | Design for ≤10 users, ≤10 concurrent runs initially | Yes |
| Q-05 | Is REGIS multi-tenant SaaS or a private/internal deployment? | Isolation strictness, RLS | Multi-org schema, single-org deploy (A-03) | Yes |
| Q-06 | Knowledge sources to ingest (CVE/NVD, CWE, ATT&CK, CAPEC, OWASP, NIST, RFCs) and licensing constraints for redistribution | Ingestion pipeline, legal | Ingest identifiers + short metadata + links; store full text only where license permits | Yes |
| Q-07 | WebSocket (as in brief) vs SSE for live events? | Transport, proxy config | WebSocket with seq replay; SSE acceptable | Preference only |
| Q-08 | Who reviews dictionary entries (Persian linguists, security reviewers)? | Review workflow roles | Two roles: technical reviewer, linguistic reviewer | Yes |
| Q-09 | Retention requirements for audit logs, findings, evidence? | Storage, privacy | Audit 1 year hot / archive 7 years configurable | Yes |

## 5. Interim risk register (top items)

| ID | Risk | Severity | Mitigation (see) |
|---|---|---|---|
| R-01 | Hermes API/behavior changes quickly between versions | High | Pin + contract tests (doc 04 §7) |
| R-02 | Hermes API server exposes terminal-level power | Critical | Private network, per-profile key, minimal toolsets, container isolation (doc 04 F9) |
| R-03 | Hermes memory/skill self-learning bypasses REGIS governance | High | Disable/contain; REGIS-owned memory and skills (F3, F5) |
| R-04 | Hermes provider fallback violates no-silent-retry rule | High | REGIS LLM Gateway + disable fallback + mismatch detection (F8) |
| R-05 | No exactly-once guarantee for runs | High | Idempotency keys + reconcile-before-retry (F4) |
| R-06 | Per-run filesystem isolation unproven | High | No file tools; REGIS MCP file access; container per project if needed (F10) |
| R-07 | Persian full-text search quality | Medium | Normalization + trigram + vector; recall tests (D-06) |
| R-08 | Single-VPS concurrency/cost limits | Medium | Explicit caps, backpressure, budgets; load test V-09 |

## 6. Research source register

Hermes sources S-01…S-12 are listed in `04_HERMES_TECHNICAL_INVESTIGATION.md` §8. Technology sources (framework docs, versions) are **not yet collected** — see verification debt in doc 05.

## 7. Recommended next steps (in order)

1. **Owner answers Q-01, Q-02, Q-03, Q-05** (these change the architecture).
2. Complete technology verification (doc 05 debt list) and, if possible, run the Hermes spike (V-01, V-04, V-07, V-08) to convert "Verify" rows into facts.
3. Write 03 (system architecture) and 11 (orchestration/state machines), since most other documents depend on them.
4. Then 07 (database) and 08 (API) together to keep entities and schemas consistent.
5. Remaining documents in dependency order; 30 (coding-agent prompt) last.
