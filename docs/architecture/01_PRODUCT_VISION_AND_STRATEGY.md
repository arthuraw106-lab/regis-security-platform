# 01 — Product Vision and Strategy

**Status:** DRAFT v0.1.

## 1. Vision
REGIS is a serious engineering platform for **defensive cybersecurity work**: a governed multi-agent system where AI accelerates analysis, but evidence, scope, approvals and human judgment decide what is true and what is allowed. It combines a cybersecurity intelligence engine with a bilingual (Persian/English) knowledge system so that every analysis is grounded in attributed, reviewed knowledge.

**One-sentence positioning:** *REGIS lets security teams run multi-agent, multi-model defensive analyses that are scoped, auditable and human-approved, backed by a curated bilingual cybersecurity knowledge base.*

## 2. Problem
- Security analysis is knowledge-heavy and repetitive (code review, dependency triage, threat modeling), but LLM output alone is unreliable: it hallucinates references, misses issues, and can be manipulated by the content it analyzes.
- Generic agent frameworks provide autonomy without governance: no enforced scope, weak audit, shared memory, provider lock-in.
- Persian-speaking security practitioners lack a rigorous, source-attributed, searchable bilingual terminology and knowledge resource tied to analysis workflows.

## 3. Principles (non-negotiable)
1. **Defensive by construction.** No offensive capability exists in the registry; scope and approvals are enforced technically.
2. **Evidence over assertion.** AI proposes; evidence, independent verification and human review confirm.
3. **Governed knowledge.** AI-generated content never becomes trusted knowledge automatically.
4. **Human in the loop.** Plans, sensitive operations, knowledge updates, skills and reports are reviewable and approvable.
5. **Provider independence with integrity.** Many models, one policy layer; refusals are respected and never circumvented.
6. **Isolation.** Project boundaries hold across data, memory, retrieval, runtime and events.
7. **Honest reporting.** Estimates labelled as estimates; unknown causes reported as unknown; limitations stated.
8. **Operability.** If an administrator cannot see what is happening, the system is not finished.

## 4. Pillars → differentiators
| Pillar | Differentiator |
|---|---|
| Intelligence engine | Hybrid deterministic + LLM pipeline; evidence and reference rules; independent verification |
| Knowledge engine | Bilingual, versioned, source-attributed, review-gated dictionary + graph + hybrid RAG |
| Multi-agent system | Configurable agents as versioned data; DAG orchestration; parallel/sequential/hybrid |
| Orchestration | PostgreSQL-authoritative state, leases, outbox, recoverable and auditable execution |
| Human-in-the-loop | Operation-bound approvals; pause/resume/cancel; comparison and review at every stage |
| Multi-model | Per-agent model assignment, hybrid workflows, comparison, refusal-safe fallback policy |
| Debugging | Confidence-labelled diagnostics; never presents hypotheses as facts |

## 5. Users and value
Security leads gain governed, repeatable assessments and audit trails; analysts gain acceleration with verified findings; curators gain a rigorous bilingual knowledge workflow; administrators gain transparent operations and cost control. (Personas in doc 02.)

## 6. Strategy
- **Build the governance spine first** (scope, approvals, audit, isolation, orchestration), then add analysis breadth. The architecture is complete from MVP; breadth grows by phases (doc 26).
- **Retire runtime risk early** with a Hermes verification spike before building on assumptions.
- **Single-VPS first, scale path preserved** through module boundaries, stateless services, Postgres-authoritative state and adapter interfaces.
- **Measure quality**: evaluation datasets for agents and retrieval gate releases.
- **Open interfaces**: provider adapters, runtime adapters, analyzers and skills extend the platform without modifying the core.

## 7. Scope boundaries
**In scope:** static analysis, source/config/dependency/SBOM/architecture/doc review, threat modeling, defensive incident analysis, vulnerability intelligence, remediation guidance, reporting, controlled lab simulations (V2).
**Out of scope (explicitly refused by design):** unauthorized scanning, exploit execution against real targets, destructive testing, credential theft, persistence, stealth/evasion, exfiltration, malware deployment, weaponization, access-control bypass, autonomous offensive operation.

## 8. Success measures
Quality: finding precision/recall on seeded sets; zero fabricated references; retrieval recall on Persian/English sets. Safety: zero scope/approval violations; zero cross-project leakage. Reliability: exactly-once-effect under faults; recovery within targets. Adoption: time-to-first-verified-finding; reviewer acceptance rate; knowledge review throughput. Cost: cost per assessment within project budgets. (Thresholds in doc 27.)

## 9. Roadmap summary
MVP: governed end-to-end code review with findings, reports, dictionary core, Hermes integration, single-VPS deployment. V1: broader assessment types, SCA/SBOM, graph explorer, full ingestion, model comparison, CVSS/risk, OIDC, skill imports. V2: lab simulation, multi-org hardening, scale-out. (Details: docs 02, 26.)
