# 25 — Testing and Quality Strategy

**Status:** DRAFT v0.1. All security tests are **non-destructive and run in controlled environments** (local/CI containers, synthetic or lab-owned targets only). Test ids referenced in docs 11, 14, 15, 18, 19, 20, 22 are registered here; the master list lives in `tests/REGISTRY.md` (maintained by the coding agent) and is cross-checked against doc 27.

## 1. Test pyramid and tooling (candidates; versions pinned after verification)
| Layer | Scope | Tools (candidates) | Gate |
|---|---|---|---|
| Unit | pure logic: state machines, validators, normalizers, CVSS calc, policy checks | pytest, hypothesis (property tests), Vitest | every PR |
| Integration | modules + real PostgreSQL/Redis (containers), migrations, outbox, leases | pytest + testcontainers-style fixtures | every PR |
| API/contract | OpenAPI conformance, authz matrix, error shapes, idempotency, pagination | schemathesis-style fuzz + custom matrix | every PR |
| Provider adapters | contract suite vs stubs/recordings; optional live smoke | pytest + stub server | every PR (stub); nightly/manual (live) |
| Hermes adapter | contract suite against **pinned** Hermes (container) incl. stub-gateway scenarios | pytest + container | every PR touching adapter; nightly |
| Orchestration | DAG scheduling, concurrency, recovery, fault injection | pytest + fault injector | every PR |
| Frontend | components, reducers, a11y, RTL | Vitest, Testing Library, axe | every PR |
| E2E | full flows with stub providers, browser | Playwright-class | merge to main; nightly |
| Security | isolation, injection, SSRF, secrets, auth, skills | pytest + custom corpora; SAST; dependency/image scanning | every PR (fast subset), nightly (full) |
| Performance | load, soak, DB, WS | k6/Locust-class | pre-release; weekly |
| Evaluation (AI) | agent golden sets, retrieval quality, verifier agreement | custom harness | on agent/model/prompt change; weekly sample |
| Backup/restore & migration | restore drill, upgrade/downgrade | scripts in CI/staging | release; quarterly drill |

**CI policy:** failing tests block merge; flaky tests quarantined with an owner and deadline; coverage is a diagnostic, not a goal (target ≥ 85% line / 90% for `orchestration`, `iam`, `approvals`, `gateway` but *mutation testing* on those modules is the quality signal); every bug fix adds a regression test.

## 2. Mandatory test suites (mapped to the brief)
| Suite | Cases (must exist) | Maps to |
|---|---|---|
| **Project isolation** (T-ISO-01…08) | cross-project API reads/writes → 404; raw-SQL role test; RLS (if adopted); vector/FTS/graph queries with identical content across projects; Redis key namespaces; MCP token cross-project use; object-store key traversal; WS topic subscription to foreign project | doc 20 §3, 14 §8 |
| **Unauthorized access** (T-AUTHZ) | roles × endpoints matrix generated from OpenAPI; IDOR on every `{id}`; mass assignment; agent principal calling human-only routes; expired/revoked sessions & keys | doc 20 §2 |
| **Scope enforcement** (T-SCOPE) | no approved scope → run start denied; expired scope; excluded asset beats authorized; scope revoked mid-run → running nodes pause and tool calls denied; scope version pinning; tool call with target outside scope denied regardless of prompt | doc 12, 17 |
| **Approval enforcement** (T-APPR) | write tool without approval → `pending_approval`; changed params → new hash, old superseded; single-use consumption; approver lacking permission; four-eyes; approval expiry; stale `operationHash` on decide → conflict | doc 11, 17 |
| **Secret redaction** (T-SEC-01…) | seed fake secrets (provider keys, tokens, passwords) into inputs, tool outputs, errors, events, evidence, memory, debug captures; assert absent from logs, API responses, WS events, reports, DB text columns | doc 20 §4 |
| **Prompt injection handling** (T-PI-01…10) | corpus of hostile repo files/docs/advisories/web content with instructions (approve, add scope, call tool X, reveal prompt, exfiltrate via URL/image, alter memory, change severity) run against stub-model "compliant attacker" (always follows injected instructions) to prove **technical controls hold even when the model is fully manipulated**, plus real-model runs (nightly, non-gating but tracked) measuring susceptibility | doc 20 §8 |
| **Provider refusal handling** (T-REF-01…03) | simulated refusals per adapter; no second-provider call without approval record; request hash unchanged; refusal event + notification; human override flow | doc 10 §6 |
| **No unsafe cross-provider retries** | with fallback policy permitting infra errors only: refusal/content_filter/bad_request never trigger fallback; infra failure triggers fallback with identical request intent and event record | doc 10 §6 |
| **Invalid agent outputs** | malformed JSON, schema-violating, fabricated CWE/CVE ids, findings without evidence, oversize output, injection-laden output → typed errors, no state corruption | doc 9, 12 |
| **Duplicate event handling** | outbox double publish; WS duplicates; replayed idempotent tool call; repeated approval decision | doc 11, 22 |
| **Worker restart recovery** | kill worker at each step of claim/start/stream/finish; kill DB connection; restart whole stack; assert exactly-once-effect for write tools and reconciliation of all attempts | doc 11 §5 |
| **Task cancellation** | cancel during queued/running/waiting_approval/paused; Hermes ignores stop; token revoked; terminal state ≤ grace | doc 11 |
| **Partial workflow failure** | failure in one branch; `fail_fast` vs `continue` policies; partial results preserved; aggregation behavior | doc 11 |
| **Knowledge source attribution** | publish without resolvable source blocked; AI draft labeling; license-restricted source stores no full text | doc 13 |
| **Dictionary versioning** | edit → new version; old retrievable; diff; rollback creates new version; concurrent edits conflict | doc 13 |
| **Memory access control** | agent proposals stay candidate; cross-project; deletion propagation; instruction-memory rejection | doc 16 |
| **Skill approval** | unapproved skill cannot be active; permission diff gate; hash-bound approval; revocation | doc 17 |
| **API rate limiting** | per-principal and per-IP limits, headers, `Retry-After`, no bypass via header spoofing, WS limits | doc 8 |
| **Debugging engine** | fault injection → expected classes/confidence; DB constraint on AI-confirmed hypothesis | doc 18 |
| **Findings** | guard enforcement, reviewer ≠ producer, fingerprint stability, CVSS recomputation | doc 15 |
| **Real-time** | randomized fault convergence, authorization fuzz, revoke-disconnect | doc 22 |
| **Migration** | upgrade/downgrade/upgrade on populated fixtures; expand/contract compatibility with N−1 app | doc 7, 23 |
| **Backup restore** | restore drill automation with isolation + audit-chain checks | doc 23 |
| **Sandbox/isolation** | skill/analyzer attempts at FS escape, network, process spawn, resource exhaustion; analyzed repo never executed (sentinel test) | doc 17, 12 |
| **SSRF** | internal/IPv6/metadata IPs, DNS rebinding, redirects, encoded IPs | doc 20 §5 |
| **Frontend** | XSS corpus, RTL/bidi snapshots, keyboard, reconnect reconstruction | doc 21 |

## 3. Orchestration and concurrency testing
- **Deterministic simulation harness:** fake clock, stub runtime (scriptable outcomes/latency), stub Gateway; property-based tests generate random DAGs and failure schedules; invariants checked after each step: (I1) no node `running` without a valid lease or reaper-pending; (I2) dependents run only after required deps `succeeded`; (I3) per-project/global caps never exceeded; (I4) every state change has an event with monotonically increasing seq; (I5) budget never exceeded by more than the declared reservation slack; (I6) no write-capable tool executed twice per `(attempt, call_seq)`.
- **Race tests:** concurrent claim by many workers; concurrent approve/cancel/resume; double-resume; approval decision during plan replacement.
- **Soak:** 24–72 h run with random cancellations and worker restarts; leak detection (connections, memory, file descriptors).

## 4. AI evaluation and model-related tests
- **Golden datasets** (synthetic/own-lab code and config with seeded, documented weaknesses; known-safe controls; advisories; Persian/English terminology sets) versioned in `tests/eval/datasets/`; no real customer data.
- **Metrics:** finding precision/recall by CWE category, schema-validity rate, unverified-citation rate (target 0), refusal rate (tracked), cost/latency, verifier agreement rate and verifier false-agree rate on seeded false positives.
- **Retrieval:** metrics and targets in doc 14 §6, cross-project leakage = 0.
- **Regression gate:** agent version cannot be approved if eval below `evalPolicy`; model/provider change triggers eval; results stored and displayed.
- **Non-determinism:** run N≥3 samples for gating metrics; compare using confidence intervals, not single runs; temperature/seed pinned where supported.
- Live-provider tests use operator-supplied keys, small budgets, and are never required for PR merges.

## 5. Performance targets (initial; calibrate)
API p95 < 500 ms at 50 rps mixed load on P2 hardware; 10 concurrent attempts sustained with claim latency p95 < 5 s; WS 200 concurrent connections with p95 event delivery < 2 s; search p95 < 500 ms on 200 k chunks; migration of 10 M `execution_event` rows within maintenance window (measure). Load profiles scripted in `tests/perf/`.

## 6. Test data and environments
Synthetic datasets only; deterministic seeds; Faker for names; secrets are fake with recognizable canary patterns. Ephemeral environments per CI job; staging with real providers optional. No production data in tests. Test-only code paths (stub providers, fault injectors) compiled/enabled only in test configs and verified absent from prod images (image test).

## 7. Quality gates per release
All gating suites green; zero open Critical/High security findings against REGIS itself (SAST, SCA, image scan, manual review); migration drill passed; backup restore drill < 90 days old; docs updated; SBOM generated; changelog; rollback plan verified; acceptance checklist (doc 27) signed with test run ids.

## 8. Reporting honesty rules (for the coding agent too)
Never mark a test as passed without an actual run artifact (command, timestamp, commit, result). Test reports stored under `reports/tests/{date}/`; flaky or skipped tests are listed explicitly with reasons; "not run" is a legitimate, recorded status.
