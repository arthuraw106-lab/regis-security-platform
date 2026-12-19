# 12 — Cybersecurity Intelligence Engine

**Status:** DRAFT v0.1. **Depends on:** 03, 09, 11, 13–15 (for data), 20. Scope is **defensive and non-destructive**: static analysis, review, intelligence, remediation guidance, controlled lab simulation. No autonomous offensive capability exists in this engine (brief §8).

## 1. Design idea
Findings should come from a **hybrid pipeline**: deterministic extractors and analyzers produce *facts and candidates*; LLM agents reason over them, explain, correlate and propose; independent verification and humans confirm. LLM output alone is never a confirmed finding.

```mermaid
flowchart LR
  A[Registered assets] --> B[Normalizers / extractors]
  B --> C[Deterministic analyzers]
  B --> D[Knowledge lookup: CWE/CVE/ATT&CK/OWASP]
  C --> E[Candidate facts]
  D --> E
  E --> F[Analysis agents propose findings]
  F --> G[Schema + evidence validation]
  G --> H[Independent verifier]
  H --> I[Finding normalization + dedupe]
  I --> J[Human review]
  J --> K[Risk classification + remediation plan]
  K --> L[Reports + posture tracking]
```

## 2. Engine modules
| Module | Responsibility | Deterministic? |
|---|---|---|
| Asset normalizer | Extract repo tree, language detection, manifests, lockfiles, IaC/config files, docs; record content hashes | Yes |
| Static analysis runner | Run vetted analyzers in a sandbox **without executing the analyzed code** (parse-only); collect SARIF-like output | Yes |
| Dependency/SCA analyzer | Parse manifests/lockfiles → components (purl) → match against advisory data (curated vulnerability references) | Yes (matching), LLM only for reachability *hypotheses* labeled as such |
| SBOM analyzer | Ingest SBOM formats (candidates: CycloneDX, SPDX — verify current specs), validate, merge with SCA | Yes |
| Config reviewer | Rule packs for common config surfaces (container, IaC, web server, CI) + LLM explanation | Hybrid |
| Threat modeler | Structured model: assets, trust boundaries, data flows, threats (STRIDE-style categories, ATT&CK/CAPEC mapping), mitigations | LLM-assisted, schema-bound, human-reviewed |
| Architecture reviewer | Compare design documents against control catalogs (e.g., NIST/ISO control families, OWASP guidance) | LLM-assisted |
| Vulnerability intel service | Query/curate CVE/CWE/CAPEC/ATT&CK/advisory records; freshness tracking | Yes (+ ingestion) |
| Defensive incident analyzer | Ingest logs/alerts/timelines provided by the user → timeline, ATT&CK-mapped hypotheses, containment/recovery checklist; read-only analysis | LLM-assisted |
| Document analyzer | Policies, advisories, pentest reports → structured claims & gaps | LLM-assisted |
| Lab simulation harness | Run **non-destructive** checks in isolated lab environments registered as `lab` assets (§6) | Controlled |
| Remediation planner | Per finding: fix options, effort, risk, verification steps; links to curated references | LLM-assisted, reviewed |
| Posture tracker | Time series: open findings by severity, MTTR, coverage, control status | Yes |

**Analyzer plug-in contract:** `analyze(asset_snapshot, config) -> list[Observation]` with `Observation{rule_id, location{path,line_range,hash}, evidence_excerpt (≤ N lines, redacted), cwe?, tool, tool_version, confidence}`; analyzers are registered as REGIS **skills/tools** (doc 17) with `access=read`, version-pinned and tested; their outputs are `untrusted-but-deterministic` facts attached to evidence.

> Tool selection (specific open-source analyzers, licenses, container sizes, rule-update policy) is an **open research item (R-12-01)**: candidates must be verified for license compatibility, offline operation, and ability to run without executing target code. Do not hardcode a vendor in the architecture; the plug-in contract above is the stable interface.

## 3. Assessment lifecycle (brief §7.2) — responsibilities
| # | Stage | Gate / guard | Backend responsibility | Agent responsibility | Human |
|---|---|---|---|---|---|
| 1 | Project creation | `project.create` | create project, defaults read-only | — | owner |
| 2 | Scope definition | scope draft | validate assets/methods/time window | assist drafting (suggest only) | author |
| 3 | Asset & repo registration | assets `validated` | fetch via egress proxy, hash, store snapshot | — | analyst |
| 4 | Input validation | no malformed/oversize/unsafe archives | safe extraction, type detection, secret scan of uploaded assets (flag, redact) | — | — |
| 5 | Assessment planning | plan `approved` if policy | build DAG from assessment template + roster | planner agent proposes nodes | reviewer approves plan |
| 6 | Human review of plan | approval record | bind plan hash | — | approve/edit |
| 7 | Defensive analysis | approved scope, valid time window | run analyzers, schedule agent nodes | analysis agents | monitor |
| 8 | Evidence collection | each claim has evidence ref | store excerpts/hashes in evidence store | cite evidence | — |
| 9 | Finding normalization | schema-valid | map to CWE/CVE, dedupe, fingerprint | propose fields | — |
| 10 | Independent verification | verifier ≠ producer, different model | schedule verifier nodes | verify claims vs evidence | — |
| 11 | Risk classification | deterministic CVSS calc when vector present; business impact human-set | compute severity, priority | suggest business impact | confirm |
| 12 | Remediation planning | per finding | store plan, link references | draft remediation | approve |
| 13 | Human approval | four-eyes on `verified` findings and report | state transitions | — | reviewer |
| 14 | Report generation | only reviewed findings by default | render templates | draft narrative sections | edit/approve |
| 15 | Closure | all findings triaged; report released | freeze snapshot, archive evidence, update posture | — | lead |

Stage transitions are API-enforced (`/assessments/{id}/advance`) with guards; skipping stages is impossible.

## 4. Assessment types (templates)
Each template = default plan DAG + required inputs + output schemas + scope method list.
- **Code review:** manifest/lang detect → static analyzers (parse-only) → per-module agent review (fan-out, bounded by file groups) → CWE mapping → verifier → aggregation. Agents access files only via `repo.read_file`/`repo.search` MCP tools, which enforce scope and path restrictions (inside registered snapshot only).
- **Configuration review:** config extractor → rule packs → agent explanation → verifier.
- **Dependency/SCA & SBOM:** component extraction → advisory match → reachability hypothesis (flagged *unverified*) → prioritization by severity, exploit-info availability (as curated data), exposure context supplied by humans.
- **Threat modeling:** guided workflow producing a structured model (assets, boundaries, flows, threats, mitigations); human edits mandatory; export to report.
- **Architecture review:** documents → control-gap analysis vs selected frameworks.
- **Defensive incident analysis:** user-provided artifacts only; timeline reconstruction; hypotheses with confidence labels; no live-system access.
- **Documentation analysis / vulnerability intelligence briefs:** claim extraction with citations to curated knowledge.
- **Lab simulation:** see §6.

## 5. Validation of results
1. Schema validity. 2. **Evidence rule:** every finding has ≥ 1 evidence item resolving to a stored snapshot location (path+hash+line range) — otherwise status `ai_unverified`, excluded from reports by default. 3. **Reference rule:** CWE/CVE/ATT&CK ids must exist in curated knowledge; invented ids are rejected. 4. **Reproducibility metadata:** tool versions, rule ids, model/agent version, context manifest hash. 5. **Independent verification** result stored (agree/disagree/inconclusive + rationale). 6. **Disagreement policy:** producer vs verifier disagreement → `conflict` record, human decides. 7. Confidence is a stored, explainable field (inputs: deterministic-tool agreement, verifier agreement, evidence strength), not a model self-rating alone.

## 6. Lab simulation boundaries (technically enforced)
- Only assets of kind `lab_environment` (v1.1 asset kind; not in 07 Part 1 yet — added in Part 2) explicitly marked isolated, owned by the org, with no route to production networks (verified by network policy at registration and per run).
- Only **allowlisted non-destructive simulations** defined as approved skills (e.g., replaying benign test vectors against a purpose-built vulnerable sample app in a throwaway container). No scanning of external addresses, no exploit frameworks, no persistence/evasion/exfiltration tooling, no credential attacks — these tools do not exist in the registry (can't be enabled by configuration).
- Every simulation requires an approval bound to (lab target, simulation id, parameters, scope version) and auto-expires; environment is created from a clean image, resource-limited, egress-denied, destroyed after the run; full audit.
- Not part of MVP (roadmap: V2).

## 7. Relationship model (feeds the knowledge graph, doc 14)
Node types: `Vulnerability(CVE)`, `Weakness(CWE)`, `AttackPattern(CAPEC)`, `Technique(ATT&CK)`, `Control`, `Standard/Requirement`, `Component(purl)`, `Dependency`, `Tool`, `Misconfiguration`, `Remediation`, `Concept`. Edge types (typed, directed, with provenance): `instance_of`, `exploits_weakness`, `affects_component`, `mapped_to_technique`, `mitigated_by`, `detected_by`, `requires_control`, `related_to`, `parent_of`, `supersedes`. Project findings link to these via `finding_reference` rows, so a finding page can show the related weakness, technique, controls and remediation references.

## 8. Posture tracking
Metrics per project/assessment over time: open findings by severity/status, age, MTTR, reopen rate, coverage (assets assessed vs registered), control status, false-positive rate by analyzer/agent (feedback loop into evaluation, doc 09 §8). Stored as periodic snapshots (immutable) to allow trend views and audit.

## 9. Acceptance criteria (excerpt)
- A fabricated CWE/CVE id emitted by a test agent is rejected and logged.
- A finding without evidence cannot reach `verified`.
- Static analysis of a repository never executes any file from it (test: repo containing a script that writes a sentinel file; sentinel never appears).
- Stage-skipping API calls fail with `state_conflict`.
- Any attempt to register a non-lab asset for simulation is denied; no tool for external scanning is discoverable in the tool registry.
