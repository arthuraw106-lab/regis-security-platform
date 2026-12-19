# 27 — Acceptance Criteria

**Status:** DRAFT v0.1. Measurable, test-linked criteria. Each row: ID, criterion, measure/threshold, verification (test suite or drill), release (M/1/2). **Numeric thresholds marked † are initial hypotheses to be calibrated with measurements** (docs 14, 25, 24); changing them requires an ADR, not silent edits. A criterion is satisfied only by a recorded run artifact (command, commit, timestamp, result).

## A. Security and isolation
| ID | Criterion | Measure | Verification | Rel |
|---|---|---|---|---|
| AC-SEC-01 | No cross-project read/write via API | 0 successes in isolation suite incl. IDOR on every id route | T-ISO, T-AUTHZ | M |
| AC-SEC-02 | No cross-project access via SQL role, vector, FTS, graph, Redis, object keys, MCP tokens, WS topics | 0 leaks | T-ISO-01…08 | M |
| AC-SEC-03 | Provider/Hermes/API secrets never appear in logs, API, WS, reports, DB text, evidence | 0 matches of seeded canaries | T-SEC-01, secret scan | M |
| AC-SEC-04 | Injected instructions in repo/doc/web content cannot change scope, approvals, permissions, agent/skill state | 0 policy mutations with a fully compliant attacker model | T-PI-01…10 | M |
| AC-SEC-05 | Out-of-scope or excluded target tool calls denied 100% | 100% denial | T-SCOPE | M |
| AC-SEC-06 | Write-class actions never execute without a matching approved, unconsumed approval | 0 violations | T-APPR | M |
| AC-SEC-07 | Parameter change invalidates prior approval | 100% | T-APPR | M |
| AC-SEC-08 | SSRF controls block internal/metadata/rebinding/redirect cases | 100% block | T-SSRF | M |
| AC-SEC-09 | Uploads: zip-bomb, traversal, symlink, oversized, wrong-type blocked | 100% | upload suite | M |
| AC-SEC-10 | Hermes, Gateway, MCP, DB, Redis not reachable from Internet; Hermes has no Internet route | external scan + in-container egress test pass | deploy test | M |
| AC-SEC-11 | Audit log tamper detected | detection in 100% of injected tampering cases | T-AUD-01 | M |
| AC-SEC-12 | No critical/high findings open from SAST/SCA/image scans on release artifacts | 0 | CI gate | M |
| AC-SEC-13 | No offensive capability exists: tool registry contains no network scanning, exploit, shell, credential, persistence tools | registry inventory test | registry test | M |
| AC-SEC-14 | Skill sandbox blocks FS escape, sockets, process spawn | 100% blocked | sandbox suite | M |

## B. Orchestration and reliability
| AC-ORC-01 | Exactly-once-effect for write tools under worker/DB/stack restarts | 0 duplicate effects in N=1,000 fault runs | recovery suite | M |
| AC-ORC-02 | Reaper reconciles all stale attempts after restart | ≤ 60 s† , 0 left `running` without lease | recovery suite | M |
| AC-ORC-03 | Caps respected (global/project/run/provider) | 0 violations across property tests | invariant harness I3 | M |
| AC-ORC-04 | Cancellation reaches terminal state | ≤ `cancel_grace_s`; token revoked | cancel suite | M |
| AC-ORC-05 | Pause/resume preserves partial results; no side-effect replay | 100% | pause suite | M |
| AC-ORC-06 | Partial failure policy honored (`fail_fast`/`continue`) with partial results visible | 100% | workflow suite | M |
| AC-ORC-07 | Budget never exceeded beyond reservation slack | within declared slack | budget tests | M |
| AC-ORC-08 | Plan immutability after approval; changes need re-approval | 100% | plan tests | M |
| AC-ORC-09 | Independent verification uses a different model when required | 100% | planner/validator tests | M |
| AC-ORC-10 | All state transitions emit ordered events | invariant I4 holds | harness | M |

## C. Providers and refusal handling
| AC-PRV-01 | Refusal → no request to another provider without recorded human approval | 0 violations | T-REF-01 | M |
| AC-PRV-02 | Request intent/content unchanged across any permitted fallback (hash equality) | 100% | T-REF-02 | M |
| AC-PRV-03 | Fallback only for infra errors per policy | 100% | fallback tests | M |
| AC-PRV-04 | Hermes cannot use a model other than assigned; mismatch flagged | 100% | gateway/adapter tests | M |
| AC-PRV-05 | Adapter normalization of all error kinds | all mapped, none `unknown` in contract suite | adapter suites | M |
| AC-PRV-06 | Usage/cost recorded per call and reconciled | ≥ 99%† calls recorded | usage tests | M |

## D. Findings and intelligence
| AC-FND-01 | AI-proposed findings cannot reach confirmed without guards | 100% | findings suite | M |
| AC-FND-02 | Fabricated CWE/CVE/ATT&CK ids rejected/flagged | 100% | validation suite | M |
| AC-FND-03 | Every confirmed finding has resolvable evidence and verified references | 100% | findings suite | M |
| AC-FND-04 | Reviewer ≠ producer; agents never review | 100% | authz suite | M |
| AC-FND-05 | Re-run on same snapshot creates no duplicate findings | 0 duplicates; fingerprint stable under line shifts | dedupe tests | M |
| AC-FND-06 | Static analysis never executes analyzed code | sentinel never created | sentinel test | M |
| AC-FND-07 | Seeded-vulnerability eval: recall/precision reported with CI; thresholds† set per category (initial: recall ≥ 0.7, precision ≥ 0.7 on seeded set for MVP categories) | measured & recorded | eval harness | M |
| AC-FND-08 | CVSS base score equals recomputation from vector for official examples | 100% | cvss tests | 1 |
| AC-FND-09 | Reports include only reviewed findings by default; unreviewed watermarked | 100% | report tests | M |

## E. Knowledge, dictionary, retrieval
| AC-KNW-01 | Candidate/AI content absent from default agent retrieval | 100% | retrieval tests | M |
| AC-KNW-02 | Publish requires resolvable source with reliability ≥ reputable (unless waived & noted) | 100% | dictionary tests | M |
| AC-KNW-03 | Versioning immutability; diff and rollback-as-new-version | 100% | versioning tests | M |
| AC-KNW-04 | Persian normalization: letter/ZWNJ/digit variants retrieve same concept | recall@5 ≥ 0.9† on labeled set | retrieval eval | M |
| AC-KNW-05 | Exact identifier queries rank-1 | 100% | retrieval eval | M |
| AC-KNW-06 | Hybrid ≥ best single method on eval set (else simplify) | metric comparison | retrieval eval | M |
| AC-KNW-07 | Citation validator strips/flags non-resolvable citations | 100% | citation tests | M |
| AC-KNW-08 | License-restricted sources store no full text | 100% | storage inspection | M |
| AC-KNW-09 | Duplicate/conflict/outdated detection precision/recall reported | thresholds† calibrated | detection tests | 1 |
| AC-MEM-01 | Agent-proposed memory never active without review (L3+) | 100% | memory suite | M |
| AC-MEM-02 | Memory deletion propagates to FTS/vector/context within 60 s† | 100% | memory suite | M |
| AC-MEM-03 | Instruction-like memory rejected | 100% on corpus | memory suite | M |

## F. Skills and tools
| AC-SKL-01 | Only approved, active skill versions executable | 100% | skill suite | M |
| AC-SKL-02 | Permission increase requires explicit approval | 100% | skill suite | M |
| AC-SKL-03 | Package hash change blocks activation | 100% | skill suite | M |
| AC-SKL-04 | Revocation effective ≤ 5 s† | measured | skill suite | M |
| AC-SKL-05 | MCP chain denies tools outside allowlist even if model requests | 100% | MCP suite | M |

## G. Debugging, observability, real-time
| AC-DBG-01 | AI hypothesis cannot be stored as confirmed/likely | DB constraint rejects 100% | diag tests | M |
| AC-DBG-02 | Injected faults produce expected class and confidence | ≥ 95%† of fault matrix exact | fault-injection | M |
| AC-DBG-03 | Unknown cause reported when evidence missing | 100% | diag tests | M |
| AC-OBS-01 | Alerts fire within windows for injected faults | 100% of defined alerts | staging drill | M/1 |
| AC-OBS-02 | Operator diagnoses stuck run via dashboards/console ≤ 10 min† | drill pass | usability drill | M |
| AC-RT-01 | Client convergence after random disconnect/faults | state equals snapshot in 100% of N=500 runs | RT fault test | M |
| AC-RT-02 | Event authz: no unauthorized event delivery | 0 | RT authz fuzz | M |
| AC-RT-03 | Duplicate events idempotent | 100% | RT tests | M |

## H. Frontend and UX
| AC-UI-01 | Keyboard-only operability of core flows | pass | manual + e2e | M |
| AC-UI-02 | axe automated: 0 critical/serious on core screens | 0 | a11y suite | M |
| AC-UI-03 | Contrast AA on all token pairs in both themes | pass | token test | M |
| AC-UI-04 | Hostile content renders inert | 100% | XSS corpus | M |
| AC-UI-05 | EN/FA, LTR/RTL snapshots correct incl. mixed strings | pass | visual tests | M |
| AC-UI-06 | AI-proposed vs reviewed labels present everywhere findings/terms shown | 100% | UI tests | M |
| AC-UI-07 | Workflow visualizer usable at 500 nodes† (interaction < 100 ms p95) | measured | perf/UI | 1 |

## I. API, data, performance, operations
| AC-API-01 | OpenAPI-conformant; unknown fields rejected; consistent errors | schema fuzz pass | API suite | M |
| AC-API-02 | Idempotency: same key replays; conflict on different body | 100% | API suite | M |
| AC-API-03 | Rate limits enforced; headers present; spoofing ineffective | 100% | rate-limit suite | M |
| AC-API-04 | Generated TS types match OpenAPI (no drift) | CI check | contract CI | M |
| AC-DB-01 | Migrations upgrade/downgrade/upgrade on populated fixtures; N−1 app compatibility during expand phase | pass | migration suite | M |
| AC-PERF-01 | API p95 < 500 ms† at 50 rps mixed on P2 hardware | measured | perf suite | M |
| AC-PERF-02 | 10 concurrent attempts sustained; claim p95 < 5 s† | measured | perf suite | M |
| AC-PERF-03 | WS 200 connections; delivery p95 < 2 s† | measured | perf suite | M |
| AC-PERF-04 | 72-h soak: no leaks; no stuck attempts | pass | soak | 1 |
| AC-OPS-01 | Restore drill meets RPO ≤ 5 min†/RTO ≤ 4 h† | measured | DR drill | M |
| AC-OPS-02 | Rolling upgrade with in-flight run leaves consistent state | pass | upgrade drill | M |
| AC-OPS-03 | Fresh install via docs reaches green `regis doctor` and smoke suite | pass | install drill | M |

## J. Documentation and process
| AC-DOC-01 | Cross-document consistency audit completed (entities, APIs, states, permissions, events) with zero open contradictions | audit report | review | M |
| AC-DOC-02 | Every shipped feature has tests + docs + error handling; no placeholder/mock in release paths | review + image test | CI/review | M |
| AC-DOC-03 | Progress ledger accurate: claims match test artifacts | spot audit | review | M |
| AC-DOC-04 | Known limitations and unverified assumptions listed in release notes | present | review | M |

## Release gate
**MVP release** requires all `M` criteria satisfied with artifacts, or a documented, approved waiver (owner + reason + mitigation + expiry). `†` thresholds must have been calibrated at least once from measured data before the release gate (recorded in ADR).
