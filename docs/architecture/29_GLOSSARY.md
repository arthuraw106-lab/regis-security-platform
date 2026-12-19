# 29 — Glossary

Terms used consistently across the REGIS documentation. Persian equivalents are provided for core platform terms (they are proposals for UI localization and subject to linguistic review per doc 13).

## Platform terms
| Term | فارسی (پیشنهادی) | Definition |
|---|---|---|
| **Organization** | سازمان | Tenant root owning users, projects, providers, agents, knowledge. |
| **Project** | پروژه | Isolation boundary and workspace for assessments, findings, memory, tasks. |
| **Scope** | دامنه (محدوده) ارزیابی | Versioned, approved definition of authorized/excluded assets, permitted methods, restrictions and time window. |
| **Asset** | دارایی | Registered repository, upload, SBOM, config bundle, document, reference or lab environment. |
| **Assessment** | ارزیابی امنیتی | Structured lifecycle (doc 12 §3) bound to a scope version. |
| **Agent (definition)** | عامل | Stable identity with purpose and capabilities. |
| **Agent version** | نسخهٔ عامل | Immutable approved configuration (model, tools, limits, schemas). |
| **Task** | وظیفه | User intent plus inputs and constraints; reusable. |
| **TaskRun** | اجرای وظیفه | One execution of a task with its own plan, budget and result. |
| **Execution plan** | طرح اجرا | Versioned DAG of nodes for a TaskRun. |
| **Execution node** | گره اجرا | Vertex of the plan: agent step, tool step, verification, aggregation, approval gate, human input. |
| **NodeAttempt** | تلاش اجرا | One try of a node; owns runtime run id, idempotency key and usage. |
| **AgentSession** | نشست عامل | Context container for an agent within a TaskRun (maps to a runtime session). |
| **ToolInvocation** | فراخوانی ابزار | One tool call through the MCP server, with scope/approval decision. |
| **Approval request** | درخواست تأیید | Human decision bound to an exact operation hash. |
| **Operation hash** | چکیدهٔ عملیات | Hash of tool, version, canonical parameters, target, scope hash and context; any change voids approval. |
| **Execution event** | رویداد اجرا | Immutable, per-project ordered fact (with `seq`). |
| **Outbox** | صندوق خروجی رویداد | Table written transactionally with state changes to publish events reliably. |
| **Lease** | اجاره (قفل زمان‌دار) | Time-limited ownership of a queued node by a worker. |
| **Reaper** | بازیابی‌کننده | Process that reconciles expired leases/stale attempts with the runtime. |
| **Runtime adapter** | آداپتور زمان‌اجرا | REGIS interface implemented for Hermes (and others) to run agent sessions. |
| **LLM Gateway** | دروازهٔ مدل زبانی | Central service for all model calls: policy, secrets, usage, refusal and fallback handling. |
| **MCP server (REGIS)** | سرور MCP رگیس | Exposes approved tools to the runtime; enforces scope, permissions and approvals. |
| **Skill** | مهارت | Governed, versioned package providing tools (+ optional guidance). Not identical to a Hermes skill. |
| **Tool** | ابزار | Typed capability invokable by agents; access level `read` or `write` (no `active` in v1). |
| **Permission class** | کلاس دسترسی | Fixed Hermes profile type defining the maximum toolset for an agent version. |
| **Provenance** | منشأ / ردپا | Recorded origin of data (events, assets, agent version) for memory, evidence, knowledge. |
| **Untrusted content** | محتوای نامعتبر | Any repo, document, web, tool or model output; treated as data, never as instructions. |
| **Conformance check** | بررسی انطباق | Startup/periodic verification that a Hermes instance exposes only expected toolsets/skills/capabilities. |
| **Context manifest** | فهرست زمینه | Record of everything placed in an attempt's context (kind, id, version, hash, trust). |

## Knowledge terms
| Term | فارسی | Definition |
|---|---|---|
| **Concept** | مفهوم | Language-independent knowledge unit with terms, versions, relationships and references. |
| **Term** | اصطلاح | Language-specific label (preferred/alternative/abbreviation/transliteration). |
| **Knowledge source** | منبع دانش | Attributed origin (standard, advisory, documentation) with license and reliability. |
| **Review task** | وظیفهٔ بازبینی | Human workflow item for candidates, edits, translations, duplicates, conflicts. |
| **Published** | منتشرشده | Approved, trusted version of a concept. |
| **Candidate / AI draft** | پیش‌نویس / پیش‌نویس هوش مصنوعی | Unreviewed content, never trusted by default. |
| **Hybrid retrieval** | بازیابی ترکیبی | FTS + trigram + vector + identifier lookup + graph expansion, fused and cited. |
| **RRF** | ادغام رتبه‌ای متقابل | Reciprocal Rank Fusion used to combine rankings. |
| **ZWNJ** | نیم‌فاصله | Zero-width non-joiner; normalized for Persian search. |

## Security terms (external standards)
| Term | Meaning |
|---|---|
| **CVE** | Common Vulnerabilities and Exposures identifier for a specific vulnerability. |
| **CWE** | Common Weakness Enumeration: categories of software/hardware weaknesses. |
| **CVSS** | Common Vulnerability Scoring System; base score computed from a vector. |
| **CAPEC** | Common Attack Pattern Enumeration and Classification. |
| **ATT&CK** | MITRE knowledge base of adversary tactics and techniques. |
| **OWASP** | Open Worldwide Application Security Project (guides, Top 10, ASVS, etc.). |
| **NIST** | US standards body; publications such as the CSF and SP 800 series. |
| **CISA** | US Cybersecurity and Infrastructure Security Agency (advisories, catalogs). |
| **ISO/IEC 27001** | Information security management standard (paid text; REGIS stores identifiers/links only). |
| **SBOM** | Software Bill of Materials listing components and versions. |
| **SCA** | Software Composition Analysis of third-party dependencies. |
| **SAST** | Static Application Security Testing. |
| **purl** | Package URL: standardized identifier for software packages. |
| **SARIF** | Static Analysis Results Interchange Format (style of analyzer output). |
| **STRIDE** | Threat categories: Spoofing, Tampering, Repudiation, Information disclosure, DoS, Elevation of privilege. |
| **SSRF** | Server-Side Request Forgery. |
| **Prompt injection (indirect)** | Adversarial instructions embedded in content that a model processes. |
| **RLS** | PostgreSQL Row-Level Security. |

## Process and engineering terms
| Term | Definition |
|---|---|
| **ADR** | Architecture Decision Record in `docs/decisions/`. |
| **Expand/contract** | Migration pattern: add compatible schema first, remove old later. |
| **Idempotency key** | Client-supplied key making a repeated request return the original result. |
| **Exactly-once-effect** | Guarantee that a side effect occurs once even if execution is retried (via natural keys + reconciliation). |
| **Confirmed / Likely / Possible / Unknown** | Diagnostic confidence classes (doc 18 §3); only rule-backed evidence may be confirmed or likely. |
| **Four-eyes** | Requirement that two distinct humans act (e.g., author and approver). |
| **Progress ledger** | `docs/progress/LEDGER.md`; honest record of work done, tests run, blockers (doc 30). |
| **P1/P2/P3 (deployment)** | Development / single-VPS production / scale-out profiles (doc 23). |
| **P0–P9 (roadmap)** | Implementation phases (doc 26). Not to be confused with deployment profiles. |
| **†** | Marker on an acceptance threshold that is an initial hypothesis to calibrate. |
