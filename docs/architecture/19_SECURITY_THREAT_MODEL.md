# 19 — Security Threat Model (REGIS itself)

**Status:** DRAFT v0.1. Method: asset-centric + STRIDE per trust boundary + AI/agent-specific threat categories. Reconcile with doc 20 (controls) — every threat below maps to controls and tests; gaps are listed in §8. Likelihood/impact ratings are **initial qualitative estimates** (L/M/H) to be reviewed by the security lead; they are not measurements.

## 1. Assets
| ID | Asset | Why it matters |
|---|---|---|
| A1 | Provider API credentials | Financial abuse, data exposure, impersonation |
| A2 | Customer source code, configs, SBOMs, documents, evidence | Confidential IP, vulnerability details |
| A3 | Findings and reports (unreleased vulnerabilities) | Highly sensitive; misuse enables attacks |
| A4 | Policy data: scope, approvals, roles, agent/skill approvals | Integrity of every safety boundary |
| A5 | User accounts, sessions, API keys, MFA secrets | Account takeover |
| A6 | Curated knowledge base | Integrity: poisoned knowledge misleads analysis |
| A7 | Project memory | Poisoning/leakage |
| A8 | Audit log | Accountability; tamper target |
| A9 | Execution state & budgets | Availability, cost control |
| A10 | Hermes runtime instances/state | Powerful toolset; transcripts may hold sensitive data |
| A11 | Backups | Aggregate copy of everything |
| A12 | Host/VPS & container platform | Root of trust |

## 2. Actors
External unauthenticated attacker; authenticated low-privilege user; malicious/compromised org member (insider); compromised API key; **malicious content author** (repo/document/advisory/web page the platform ingests); malicious or compromised third-party skill author; compromised dependency/supply chain; compromised or misbehaving LLM provider; **manipulated model** (prompt-injected or hallucinating); curious cross-project user; operator mistakes.

## 3. Trust boundaries and data flows
```mermaid
flowchart LR
  subgraph TB0[Untrusted: Internet / user devices]
    U[Users/API clients]
    W[Web sources]
  end
  subgraph TB1[Edge]
    P[Reverse proxy]
  end
  subgraph TB2[App plane]
    API[API/WS]
    WK[Workers]
    GW[Gateway]
    MCP[MCP server]
    TS[Tool sandboxes]
  end
  subgraph TB3[Runtime plane: low trust]
    H[Hermes]
  end
  subgraph TB4[Data plane]
    PG[(PostgreSQL)]
    RD[(Redis)]
    OB[(Evidence store)]
  end
  subgraph TB5[External services]
    LLM[(LLM providers)]
  end
  U-->P-->API
  API-->PG
  WK-->H
  H-->GW-->LLM
  H-->MCP-->TS
  MCP-->PG
  WK-->PG
  W-.egress proxy.->WK
```
Boundary notes: **Hermes and every model are treated as low-trust components** (they process untrusted content and may be manipulated); they have no direct access to PG/Redis/secrets. Content from repos/docs/web/tools/models crosses into REGIS only as *data*.

## 4. Threat catalogue
Rating: L=likelihood, I=impact (L/M/H). Controls reference doc 20 sections (§) and doc 04/09/10/11/17.

### 4.1 Spoofing
| ID | Threat | L/I | Mitigations | Residual |
|---|---|---|---|---|
| S1 | Credential stuffing / brute force | H/H | Throttling, lockout, MFA, breached-password check (20 §1) | Low |
| S2 | Session theft (XSS, network) | M/H | HttpOnly/Secure cookies, CSP, short idle timeout, rotation (20 §1,6) | Low–Med |
| S3 | API-key leakage | M/H | Hashed storage, scoped/expiring keys, secret scanning, rotation | Med |
| S4 | Forged internal calls to Hermes/Gateway/MCP | M/H | Private network, per-profile/per-attempt tokens, no public exposure (20 §7) | Low |
| S5 | Spoofed knowledge source (DNS/MITM, typosquat) | M/M | Pinned hosts, TLS verification, snapshot hashing, review (13 §5) | Low–Med |

### 4.2 Tampering
| ID | Threat | L/I | Mitigations | Residual |
|---|---|---|---|---|
| T1 | Modify approved scope/approval/agent/skill data | M/H | Immutable versions, DB grants, human-only routes, audit hash chain (07, 20 §2) | Low |
| T2 | Parameter change after approval (TOCTOU) | M/H | `operation_hash` binding + supersede + single consumption (11, 17 §6) | Low |
| T3 | Audit log tampering | L/H | Append-only role, hash chain, off-host export (20 §10) | Low |
| T4 | Poisoned curated knowledge | M/H | Review workflow, source attribution, no AI auto-publish, checksums (13) | Med |
| T5 | Poisoned memory | M/M | Candidate state, provenance, instruction-memory validator, review (16) | Med |
| T6 | Malicious skill/package | M/H | Validation, tests, human approval, sandbox, hash-bound approvals (17) | Med |
| T7 | Supply-chain compromise of REGIS dependencies/images | M/H | Pinning w/ hashes, SCA, image scan, SBOM, minimal images (20 §11) | Med |

### 4.3 Repudiation
| ID | Threat | L/I | Mitigations | Residual |
|---|---|---|---|---|
| R1 | User denies approving an operation | L/M | Approval record with bound operation, actor, timestamp, audit chain, MFA for approvers | Low |
| R2 | Agent action untraceable | M/M | Tool invocations + events + attempt tokens tie actions to attempt/agent version | Low |

### 4.4 Information disclosure
| ID | Threat | L/I | Mitigations | Residual |
|---|---|---|---|---|
| I1 | Cross-project/cross-org data access | M/H | Layered isolation incl. RLS option, per-project Hermes/MCP binding, vector filtering (20 §3, 14 §1) | Low–Med |
| I2 | Provider secret exposure (logs, UI, memory dump) | M/H | Envelope encryption, Gateway-only decryption, redaction, no secrets to frontend | Low |
| I3 | Sensitive data sent to LLM providers | H/H | Provider allowlists per project, data classification, minimal context, no-training/retention settings **to be verified per provider**, user warnings | **Med–High (inherent)** |
| I4 | Exfiltration via manipulated agent | M/H | No network tools, egress deny, output validation, safe rendering (20 §8) | Low–Med |
| I5 | Secrets inside analyzed repos leak into evidence/reports | H/M | Secret scanning + redaction at ingest, evidence redaction report | Med |
| I6 | Backup theft | L/H | Encrypted backups, key separation | Low |
| I7 | Hermes transcripts/state expose data | M/M | Ephemeral sessions, state wipe, access restricted to private net | Med |
| I8 | Information leaks via verbose errors/timing | M/L | Generic errors, 404 for foreign resources | Low |

### 4.5 Denial of service / resource abuse
| ID | Threat | L/I | Mitigations | Residual |
|---|---|---|---|---|
| D1 | API flooding | H/M | Edge + app rate limits, body size caps | Low |
| D2 | Runaway agent cost/loops | H/M | Budgets, max iterations/tool calls, loop detection, per-project caps (11 §6) | Low–Med |
| D3 | Zip bombs / huge repos / parser bombs | M/M | Extraction limits, parser sandbox, timeouts (20 §5) | Low |
| D4 | Provider rate-limit exhaustion by one project | M/M | Per-project fair share, quotas | Low |
| D5 | DB/Redis exhaustion | M/H | Pool budgets, statement timeouts, outbox backpressure | Med |
| D6 | Single-VPS saturation | H/M | Explicit capacity limits, backpressure, monitoring (23, 24) | Med (inherent) |

### 4.6 Elevation of privilege
| E1 | Broken access control / IDOR | M/H | Central policy engine, project-scoped queries, matrix tests | Low |
| E2 | Prompt injection leading to policy change or out-of-scope action | H/H | Capability minimization, server-side enforcement, immutable policy tables (20 §8) | Low–Med |
| E3 | Escape from Hermes/tool sandbox | L/H | Non-root, read-only FS, seccomp, no host mounts/socket, resource limits; evaluate gVisor-class isolation | Low–Med |
| E4 | Agent self-approves or acts as reviewer | M/H | Agents never hold approval permissions; reviewer ≠ producer rule (15 §1) | Low |
| E5 | Skill gains privileges on update | M/H | Permission-diff gate, version-bound approval | Low |
| E6 | SSRF to metadata/internal services | M/H | Egress proxy, IP-range blocking, DNS re-check (20 §5) | Low |

### 4.7 AI-specific
| ID | Threat | L/I | Mitigations | Residual |
|---|---|---|---|---|
| AI1 | Indirect prompt injection via repo/doc/web/advisory | H/H | See E2; quarantine reader; suspected_injection reporting | Med (analysis quality can still be degraded) |
| AI2 | Hallucinated vulnerabilities/references | H/M | Evidence rule, resolvable references, independent verification, human review (12 §5, 15) | Low–Med |
| AI3 | Missed vulnerabilities (false sense of security) | H/H | Reports state scope/limits explicitly; coverage metrics; no "clean bill" claims; analyzer + agent combo | **Med–High (inherent)** |
| AI4 | Model refusal circumvention by REGIS (policy risk) | L/H | No rewriting/disguising; human-approved model override on unchanged request (10 §6) | Low |
| AI5 | Misuse of REGIS for offensive purposes | M/H | No offensive tools in registry, scope enforcement, lab-only simulation, audit, terms of use | Med (inherent; design limits capability, cannot stop all misuse of analysis output) |
| AI6 | Provider/model silently changed or degraded | M/M | Model/version pinning where available, eval regression gates, drift monitoring | Med |
| AI7 | Poisoned embeddings/retrieval manipulation | L/M | Source trust weights, review, project isolation | Low–Med |
| AI8 | Training/retention of customer data by providers | M/H | Per-provider data-handling verification (open item), allowlists, opt-outs | **Med (needs verification)** |

## 5. Abuse-case tests (feed doc 25)
Each threat ID has ≥ 1 automated test or an explicit manual drill (e.g., E3 container-escape review, I3 provider data-handling checklist). Priority automated suites: isolation (I1), approval binding (T2), prompt injection corpus (E2/AI1), SSRF (E6), secret redaction (I2/I5), auth (S1–S3), skill gates (T6/E5), DoS limits (D1–D3).

## 6. Hermes-specific risks (from doc 04)
Full-power API server (E3/S4): private network + per-profile key + minimal toolsets + conformance check. Self-learning memory/skills (T5/T6/AI1): disabled/contained. Provider fallback (AI4): disabled, gateway-fronted, mismatch detection. Unproven per-run FS isolation (I1/E3): no file tools; per-project instances. Fast release cadence (T7): pinned version + contract tests.

## 7. Secure deployment baseline
See doc 20 §13; doc 23 will map each item to the Compose profiles.

## 8. Open items / residual risk register
| ID | Item | Owner decision needed |
|---|---|---|
| TM-01 | Provider data-handling terms (retention/training) for each supported provider — not verified | Verify (VP-series) before onboarding any customer data |
| TM-02 | Decide RLS adoption (pooling compatibility) | Spike |
| TM-03 | Sandbox runtime strength (container vs gVisor-class) for parsers/skills | Spike + risk acceptance |
| TM-04 | Legal/ethical use policy and abuse handling for the platform's own users | Product/legal |
| TM-05 | Inherent risk AI3 (false negatives) — acceptable-use language in reports | Product/legal |
| TM-06 | Multi-tenant SaaS vs single-org assumption (Q-05) changes I1 priority | Owner |

## 9. Review cadence
Re-run this model when: a new trust boundary or external integration is added, Hermes is upgraded, a new provider/skill class is introduced, or a security incident occurs.
