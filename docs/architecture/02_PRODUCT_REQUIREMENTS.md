# 02 — Product Requirements

**Status:** DRAFT v0.1. Requirement ids (`FR-*`, `NFR-*`, `US-*`) are referenced by the roadmap (26) and acceptance criteria (27). Release tags: **MVP**, **V1**, **V2**, **LT** (long-term). The MVP preserves the full architecture (all module boundaries, state machines, isolation and approval mechanisms exist from day one); it narrows *breadth*, not *rigor*.

## 1. Target users and personas
| Persona | Needs | Key permissions |
|---|---|---|
| **Sara — Security Lead** | defines scope, approves plans/reports, tracks posture | scope.approve, plan.approve, finding.review, report.release |
| **Reza — Application Security Analyst** | runs code/config/SCA assessments, triages findings | task.run, finding.write, asset.manage |
| **Neda — Security Researcher / Knowledge curator** | maintains dictionary, reviews concepts, vulnerability intelligence | knowledge.suggest/review |
| **Ali — Platform Administrator/DevSecOps** | operates REGIS, providers, budgets, backups | provider.manage, admin.read, skill.approve |
| **Mina — Reviewer/Auditor** | independent verification, audit review | finding.review, audit.read |
| **Dev — Agent/Skill Developer** | builds agents/skills/analyzers | agent.manage, skill.manage |
| **Viewer — Stakeholder/Engineer** | reads findings/reports, remediation | read-only |

## 2. Core use cases and journeys
1. **Assess a repository** (UC-1): create project → define scope → register repo → plan → approve plan → run code-review assessment → inspect live execution → verify findings → triage → remediation plan → report → release.
2. **Review a dependency/SBOM posture** (UC-2) including re-evaluation on new advisories.
3. **Threat model a system** (UC-3) with guided workflow.
4. **Research a security concept** (UC-4): bilingual dictionary lookup, relationships, references; suggest improvements.
5. **Curate knowledge** (UC-5): import sources, review candidates, resolve duplicates/conflicts.
6. **Compare models** (UC-6) on the same task; choose model per agent.
7. **Operate and debug** (UC-7): monitor agents, diagnose failures, manage costs.
8. **Extend** (UC-8): add an agent or skill through validation and approval.

Journey UC-1 timeline (acceptance-bearing): scope approval → plan review → live run (graph, agent monitor) → approval gates for write-class actions → findings appear as `ai_proposed` → verification → human triage → report release (approval-gated).

## 3. Functional requirements
(Priority: M=MVP, 1=V1, 2=V2)

### 3.1 Identity, org, projects, scope
| ID | Requirement | Rel |
|---|---|---|
| FR-IAM-1 | Email/password auth with MFA (TOTP), sessions, API keys | M |
| FR-IAM-2 | RBAC with org and project roles; central policy engine | M |
| FR-IAM-3 | OIDC login | 1 |
| FR-PRJ-1 | Projects with members, objectives, execution limits | M |
| FR-PRJ-2 | Assets/repositories registration with validation and snapshots | M |
| FR-SCP-1 | Versioned scopes with approval, expiry, exclusions; enforcement at tool level | M |
| FR-SCP-2 | Scope dry-run check API | M |

### 3.2 Agents, models, orchestration
| FR-AGT-1 | Agent registry with immutable approved versions, role templates | M |
| FR-AGT-2 | User-configurable number of agents, parallel/sequential/DAG/hybrid | M |
| FR-AGT-3 | Agent evaluation harness gating approval | 1 |
| FR-PRV-1 | Provider/model registry, encrypted credentials, health, usage/cost tracking | M |
| FR-PRV-2 | ≥ 2 providers at MVP (OpenAI-compatible + one native, e.g., Anthropic); Gemini adapter | M / 1 |
| FR-PRV-3 | Model comparison runs | 1 |
| FR-PRV-4 | Refusal handling per doc 10 §6; fallback policy | M |
| FR-ORC-1 | Task/TaskRun/Plan/Node/Attempt model and state machines (doc 11) | M |
| FR-ORC-2 | Pause/resume/cancel, recovery after restart, retries, budgets | M |
| FR-ORC-3 | Independent verification nodes, conflict detection | M |
| FR-ORC-4 | Planner-agent-generated plans with human review | M |
| FR-RUN-1 | Hermes runtime adapter and conformance check | M |

### 3.3 Security engine
| FR-SEC-1 | Code review assessment (static, parse-only analyzers + agents) | M |
| FR-SEC-2 | Configuration review | 1 |
| FR-SEC-3 | Dependency/SCA + SBOM analysis, advisory re-evaluation | 1 |
| FR-SEC-4 | Threat modeling workflow | 1 |
| FR-SEC-5 | Architecture review; incident analysis (defensive); document analysis | 1 / 2 |
| FR-SEC-6 | Lab simulation (isolated, non-destructive, allowlisted) | 2 |
| FR-FND-1 | Findings lifecycle, evidence, references, dedupe/correlation | M |
| FR-FND-2 | CVSS deterministic computation; risk matrix | 1 (basic severity at M) |
| FR-FND-3 | Remediation planning, assignment, SLA, notifications | 1 |
| FR-RPT-1 | Report generation (Markdown/PDF) with release approval | M |
| FR-RPT-2 | DOCX export, templates, posture analytics | 1 |

### 3.4 Knowledge
| FR-KNW-1 | Bilingual dictionary with versions, sources, review workflow | M |
| FR-KNW-2 | Hybrid search (FTS+vector+id) with citations; Persian normalization | M |
| FR-KNW-3 | Knowledge graph relations and explorer | 1 (relations model at M) |
| FR-KNW-4 | Source ingestion (CWE, CAPEC, ATT&CK, OWASP metadata) with review | 1 (CWE at M) |
| FR-KNW-5 | Duplicate/conflict/outdated detection | 1 |
| FR-MEM-1 | Layered memory with provenance, review, deletion | M (project + session layers), 1 (user/team) |

### 3.5 Human-in-the-loop, skills, tools
| FR-HIL-1 | Approval center, operation-bound approvals, policies per category | M |
| FR-HIL-2 | Inspect/pause/resume/cancel, compare outputs, review evidence | M |
| FR-SKL-1 | Skill registry, validation, tests, approval, rollback | M (first-party skills + pipeline), 1 (third-party/imported) |
| FR-SKL-2 | MCP enforcement chain | M |

### 3.6 Debugging, observability, admin
| FR-DBG-1 | Structured logs, traces, correlation, error taxonomy | M |
| FR-DBG-2 | Diagnostic reports with confidence classes; dev/user views | M (rules core), 1 (LLM explainer) |
| FR-OBS-1 | Metrics, dashboards, alerts, health | M (core), 1 (full set) |
| FR-ADM-1 | Admin console, usage/cost, audit with chain verification | M |
| FR-UI-1 | Full frontend per doc 21 (EN/FA, RTL, cyber theme + high-readability) | M (core screens), 1 (all) |
| FR-RT-1 | Real-time events with replay/snapshot | M |
| FR-DEP-1 | Single-VPS deployment, backups, upgrade/rollback | M |

## 4. Non-functional requirements
| ID | Requirement | Verification |
|---|---|---|
| NFR-SEC-1 | All controls in doc 20 implemented and tested; zero cross-project leakage | doc 25/27 |
| NFR-SEC-2 | Defensive boundary: no offensive tooling; technical scope enforcement | T-SCOPE, tool registry test |
| NFR-REL-1 | No loss/duplication of effects across restarts (exactly-once-effect for write tools) | recovery suite |
| NFR-PERF-1 | Targets in doc 25 §5 (initial, calibrated) | perf suite |
| NFR-SCAL-1 | Documented path from P2 to P3 without redesign | doc 23 |
| NFR-OBS-1 | Admin diagnoses stuck run from dashboards ≤ 10 min | usability drill |
| NFR-A11Y-1 | WCAG 2.2 AA for core flows | axe + manual |
| NFR-I18N-1 | EN/FA UI, correct bidi | snapshot tests |
| NFR-MNT-1 | Module boundaries enforced by lint; docs updated with code | CI |
| NFR-PRIV-1 | Data minimization to providers; provider allowlists per project; retention/deletion tools | tests |
| NFR-HON-1 | UI/report labels distinguish AI-proposed vs reviewed content; costs labelled estimates | UI tests |
| NFR-COST-1 | Budgets enforced; per-run cost visible | orchestration tests |

## 5. Permission requirements
Defined in doc 07 (`role_permission`) and doc 08 per endpoint. Separation-of-duties rules in doc 20 §2 (four-eyes configurable; agents never reviewers/approvers).

## 6. Operational requirements
Backups with restore drills, upgrade/rollback runbooks, alerting with runbooks, provider key rotation, capacity limits configured and documented, audit retention policy, incident response runbook (doc 24 §6, 23 §6–7).

## 7. User stories with acceptance criteria (representative; full backlog tracked in `docs/progress/BACKLOG.md`)
**US-1 (UC-1, M).** *As a Security Lead, I want to approve an assessment scope with exclusions and an expiry, so that no analysis can touch anything outside it.*
- Given a scope v1 approved until D, when an agent requests a file in an excluded asset, then the call is denied with `scope_violation` and an audit event.
- Given scope expiry passes, new runs cannot start and running nodes pause.
- Given I edit an approved scope, a new draft version is created and v1 stays immutable.

**US-2 (M).** *As an Analyst, I want to start a code-review run with N agents, so that independent parts are analyzed in parallel.*
- Given `requestedAgents=3` and project cap 5, the plan contains ≤ 3 parallel analysis nodes plus verification/aggregation; run state is visible live.
- Given a worker crash mid-run, then after restart the run resumes without duplicating write effects.

**US-3 (M).** *As a Security Lead, I want to inspect and approve the execution plan before analysis starts.*
- Plan view shows nodes, agents, models, tools, estimated cost; approval binds to plan hash; editing the plan requires re-approval.

**US-4 (M).** *As a Reviewer, I want AI-proposed findings to remain unconfirmed until verified and reviewed.*
- API/UI cannot move `ai_proposed` to `triaged` without evidence, independent verification (for AI-origin) and a human reviewer ≠ producer.

**US-5 (M).** *As an Admin, I want to configure providers with encrypted keys and assign models to agents.*
- Keys never appear in any response/log; changing an agent's model creates a new agent version needing approval.

**US-6 (M).** *As an Analyst, I want to see why a run failed and what to do.*
- Failure view shows cause with confidence badge; `unknown` states list missing evidence; retry suggestions respect side-effect rules.

**US-7 (M).** *As any user, I want to search the dictionary in Persian or English.*
- Query "تزریق SQL" and "SQL injection" return the same concept; results show source, verification date and review status; ZWNJ/letter variants are tolerated.

**US-8 (M→1).** *As a Curator, I want AI-drafted terms to enter a review queue rather than the trusted dictionary.*
- Draft without resolvable source cannot be submitted; approved versions are immutable; diff and history available.

**US-9 (M).** *As a Security Lead, I want approvals bound to exact operations.*
- Changing any parameter of a pending/approved operation invalidates the approval; the approval screen shows the exact bound operation.

**US-10 (1).** *As an Analyst, I want to compare outputs of two models on the same input.*
- Same unchanged input runs on N models; side-by-side results with cost/latency/schema validity; no automatic winner.

**US-11 (M).** *As an Admin, I want to see system health, queue, cost and alerts.*
- Dashboard reflects injected provider outage within 1 min; budget alert at 80%.

**US-12 (M).** *As a Developer, I want to add a skill safely.*
- Upload → validation → tests → permission-diff approval → activation; tampering with package hash blocks activation; rollback available.

**US-13 (1).** *As an Analyst, I want SBOM re-evaluation when new advisories arrive.*
- New advisory import creates proposed findings for matching components with `inconclusive` for unsupported ecosystems.

**US-14 (M).** *As a user, I want a provider refusal explained and handled safely.*
- Refusal is recorded with original context; no automatic retry through another model; I can edit the task or explicitly approve another model for the unchanged request.

**US-15 (M).** *As a Security Lead, I want reports to include only reviewed findings by default.*
- Unreviewed findings require explicit inclusion and are watermarked; release needs approval.

## 8. Release scoping
**MVP (target: end-to-end defensive code review with full governance):** FR items marked M above; one primary provider path verified end-to-end plus a second adapter; Hermes integration with conformance; EN+FA UI for core screens; dictionary core (search, versions, review workflow, seeded CWE); findings lifecycle; reports (MD/PDF); deployment P2 with backups and observability core.
**V1:** config review, SCA/SBOM, threat modeling, model comparison, knowledge graph explorer, full ingestion set, CVSS/risk matrix, remediation/SLA, DOCX, OIDC, full dashboards/alerts, third-party skill import, Gemini adapter, eval harness gating.
**V2:** lab simulations (isolated/non-destructive), architecture/incident/doc analyzers matured, multi-org SaaS hardening (RLS mandatory), P3 scale-out profile, Temporal-class engine evaluation, advanced analytics/posture benchmarking.
**LT:** federated knowledge sharing across orgs (reviewed), additional runtimes behind `RuntimeAdapter`, optional local models, marketplace for skills (signed), compliance report packs.

## 9. Feature dependency map (summary)
IAM → Projects/Scope → Approvals → MCP/Skills → Gateway/Providers → Runtime adapter → Orchestration → Events/Realtime → Agents/UI monitor → Assessments/Findings → Reports. Knowledge/Retrieval → (Assessments, Dictionary UI). Observability/Debugging span all. Details in doc 26.
