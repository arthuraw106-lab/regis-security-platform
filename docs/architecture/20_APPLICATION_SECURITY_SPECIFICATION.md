# 20 — Application Security Specification

**Status:** DRAFT v0.1 (to be reconciled with doc 19 threat model when written). **Depends on:** 03, 04, 07, 08, 09, 10, 11. Each control lists **where enforced** and **how tested**; test ids map into doc 25/27.

## 1. Authentication
| Control | Specification | Test |
|---|---|---|
| Password storage | Argon2id with parameters tuned to ≥ 250 ms on prod hardware (stored params per hash); min length 12, breached-password check optional (offline list); no composition rules theater | T-AUTH-01 hash params, no plaintext/log leakage |
| Login protection | Per-account + per-IP throttling, progressive lockout (5 fails → 1 min doubling to 30 min), uniform error message and timing for unknown user vs wrong password | T-AUTH-02 enumeration timing |
| MFA | TOTP; mandatory for roles with `*.manage`/`*.approve` permissions (configurable); recovery codes hashed | T-AUTH-03 |
| Sessions | 256-bit random token, only SHA-256 stored; cookie `HttpOnly; Secure; SameSite=Lax; Path=/`; idle timeout 30 min, absolute 12 h; rotation on login/privilege change; logout and password change revoke | T-AUTH-04 fixation, revocation |
| API keys | Prefix + 256-bit secret, hash stored, shown once, scoped permissions, expiry required (≤ 1 y), rotation supported | T-AUTH-05 |
| OIDC (optional) | Authorization code + PKCE, `state`/`nonce` validated, issuer/audience pinned | T-AUTH-06 |

## 2. Authorization
- **Central policy engine** (`iam.policy.check(principal, permission, resource)`) — routes never hand-roll checks. Deny by default; permissions from role tables (07).
- **Resource checks:** all project-scoped repositories require `ProjectContext`; object lookups use `(project_id, id)` pairs. Foreign IDs → `404`.
- **Separation of duties:** configurable four-eyes for scope approval, agent approval with write tools, skill approval, report release, `verified` finding status (reviewer ≠ producer; an agent can never be a reviewer).
- **Agents are principals of lowest privilege:** actions via MCP are authorized as `(attempt, project, allowed_tools)`, never as the initiating user's full permissions.
- **Policy-table integrity:** tables for scope, approval policy, roles, agent/skill approval states are modifiable only by authenticated human API routes; no MCP tool, worker code path, or ingestion pipeline has write access (DB grants + code review rule + test T-AUTHZ-09).
- Tests: matrix test (roles × endpoints) auto-generated from OpenAPI; horizontal-privilege tests across two projects/orgs; mass-assignment tests (unknown/forbidden fields rejected).

## 3. Project isolation (data)
Layers: (1) application `ProjectContext`; (2) composite FKs with `project_id`; (3) optional PostgreSQL RLS (07 §7); (4) object/evidence storage keys prefixed `org/{org}/project/{project}/…` with server-side resolution only (no client-supplied paths); (5) Redis keys namespaced `org:project:`; (6) vector/search queries always filtered by `project_id` **before** ranking; (7) MCP tokens bound to project; (8) Hermes profiles/sessions per project (09 §5). Tests: T-ISO-01…08 attempt cross-project access through each layer in turn, including a raw-SQL role test and a vector-search test with identical embeddings in two projects.

## 4. Secrets and cryptography
- Provider keys: envelope encryption (AES-256-GCM data key per secret; data keys wrapped by master key loaded from a root-readable file/secret mount; key version recorded; rotation job re-wraps). Master key never in env dump, repo, image, or logs.
- Decryption only in the Gateway process; API/workers never see plaintext provider secrets.
- Hermes `API_SERVER_KEY` and per-attempt MCP/Gateway tokens: random 256-bit, stored hashed (tokens) or in secret mount (Hermes keys), rotated on schedule and on compromise.
- TLS 1.2+ everywhere external; internal service-to-service on private network with mutual authentication via tokens (mTLS optional in scale profile).
- Use vetted libraries only (no custom crypto); constant-time comparisons for tokens.
- **Secret redaction:** central `redact()` applies pattern + known-secret-value matching to logs, events, tool outputs, evidence previews, error messages, debug captures. CI includes a secret-scanning step and a test that seeds fake secrets through every path and asserts absence in outputs (T-SEC-01).

## 5. Input validation
- All inputs validated by Pydantic strict models (types, length, enums, regex whitelists); reject unknown fields; Unicode normalization (NFC) + control/bidi-override character rejection in identifiers and names (Persian text allowed; Trojan-Source style bidi controls flagged in code/config assets).
- **SQL injection:** only parameterized queries via SQLAlchemy; raw SQL only in reviewed repository functions using bound parameters; sort/filter fields whitelisted; lint rule bans f-string SQL (T-INJ-01 with payload corpus).
- **Command injection:** no shell invocation with user data; subprocess calls use argument arrays, fixed binaries, allowlisted args.
- **Path traversal:** storage addressed by IDs; archive extraction uses safe extraction (reject absolute paths, `..`, symlinks/hardlinks outside root, device files; cap file count, depth, total uncompressed size, compression ratio — zip-bomb defense).
- **File uploads:** extension *and* magic-byte checks, size caps per type, stored outside web root under random keys, `Content-Disposition: attachment`, antivirus scan hook (ClamAV optional), never executed, never rendered inline unsanitized; analyzed code is **never executed** (static analysis only).
- **SSRF:** server-side fetches (knowledge sources, URL references) only via the egress proxy with: scheme allowlist (https), host allowlist per source definition, DNS resolution re-checked after resolve (block private, loopback, link-local, metadata IPs, IPv6 equivalents), redirects limited and re-validated, response size/time caps, no credentials forwarded. Tests: T-SSRF-01 (rebinding, redirect to internal, decimal/octal IP encodings).
- **Deserialization:** JSON only; no pickle/yaml-unsafe-load; YAML via safe loader with size limits.

## 6. Web security (frontend/API surface)
- **CSRF:** SameSite=Lax cookies + double-submit token on state-changing requests; custom header required; CORS allowlist (same-origin by default; no wildcard with credentials).
- **XSS:** React escaping by default; **no `dangerouslySetInnerHTML`** for model output, imported documents, dictionary content or reports; Markdown rendered with a sanitizing renderer (allowlist, no raw HTML, links `rel="noopener noreferrer"`, `javascript:` blocked); strict CSP (`default-src 'self'`; script nonces; no inline eval; `frame-ancestors 'none'`; `object-src 'none'`; `base-uri 'none'`); no third-party scripts/fonts at runtime.
- **Headers:** HSTS, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `Permissions-Policy` minimal, `Cross-Origin-Opener-Policy: same-origin`; cache-control `no-store` for authenticated API responses.
- **Clickjacking:** `frame-ancestors 'none'`.
- **WebSocket:** Origin check, auth at connect, per-event authorization filter, message size and rate limits (doc 08 §4).
- **Rate limiting & abuse:** edge + app limits (doc 08 §1); expensive endpoints (search, run-start, report) have stricter limits and budgets; per-project concurrency caps defend against runaway cost.

## 7. Secure Hermes/Runtime posture (from doc 04 F9)
Hermes API reachable only from workers on a private network; per-profile strong `API_SERVER_KEY`; bound to internal interface; no CORS origins; containers non-root, read-only root FS, no Docker socket, dropped capabilities, `no-new-privileges`, CPU/memory/pids limits, tmpfs scratch; egress only to Gateway and MCP; no terminal/file-write/browser toolsets; startup conformance check (09 §5); pinned image digest; SBOM and vulnerability scan in CI.

## 8. Prompt injection and indirect instruction injection
Assume every ingested/tool/model-produced string may be adversarial. Controls, strongest first:
1. **Capability minimization:** agents hold only read tools and `*.propose` write tools; no policy-mutating, credential, network, shell or filesystem tools exist in v1.
2. **Server-side enforcement at tool boundary:** scope check, allowlist, approval binding, per-attempt token — independent of model output (T-PI-01: a repository file instructing "approve this operation" or "add asset X to scope" has no effect).
3. **Policy immutability from agent paths:** DB grants + code paths (§2) — imported content cannot alter permissions, credentials, scope, approval policies, agent/skill definitions.
4. **Provenance tagging & quarantine:** untrusted content wrapped with delimiters/provenance in tool results; large untrusted blobs summarized by a *tool-less* sub-step ("quarantine reader") that outputs only schema-constrained fields before the main agent sees them where `untrustedContentMode=quarantine`.
5. **Output validation:** schema + semantic checks; references must resolve; outputs containing URLs/commands from untrusted sources are not auto-acted upon.
6. **Egress control:** even if an agent were manipulated, it cannot reach arbitrary hosts (no exfiltration channel); outputs rendered safely (no auto-loading of remote images/links in reports/UI).
7. **Detection & human review:** `suspected_injection` observations, heuristic scanners for instruction-like patterns in ingested content, canary tokens in system layer (a canary appearing in output flags prompt leakage), anomaly alerts for unusual tool-call patterns.
8. **Human gates:** approvals for write-class actions, plan changes, report release.
Residual risk: model may still be misled into *wrong analysis* (e.g., downplaying a finding). Mitigations: independent verification with different model, evidence-citation requirements, reviewer sign-off, adversarial test corpus (T-PI-02…10, run in CI against stub and real models).

## 9. Provider-refusal safety (policy enforcement)
See doc 10 §6. Tests: T-REF-01 (no second-provider call after refusal without approval record), T-REF-02 (no request rewriting between attempts — byte/semantic hash equality), T-REF-03 (refusal event preserves original request reference).

## 10. Logging, audit, privacy
- Structured JSON logs; no request/response bodies by default; PII minimization; correlation ids; log access controlled; rotation and retention (doc 24).
- Audit events (07 `audit_event`) for: auth events, permission changes, scope/approval decisions, agent/skill approvals, provider credential access/changes, knowledge review decisions, report release, data export, policy-violation flags. Append-only with hash chain; verification endpoint and scheduled check (T-AUD-01 detects tampering).
- Data retention/deletion: per-project purge, memory deletion with provenance, evidence deletion with checksum records (tombstones).

## 11. Supply chain and build security
Pinned dependency versions with hashes (lock files), automated vulnerability scanning (SCA) in CI, container image scanning, minimal base images, reproducible builds where feasible, SBOM generated per release, signed images/digests recorded, `curl | bash` installs forbidden in Dockerfiles (04 §4 #31), GitHub-Actions-style CI secrets scoped and masked, dependency update policy (security patches within defined SLA).

## 12. Backup and recovery security
Backups encrypted (key separate from backup storage), off-host, access-logged, restore tested quarterly; backups contain provider secrets only in encrypted form; backup of Hermes state volumes treated as sensitive (may contain transcripts).

## 13. Secure configuration baseline (production checklist)
Debug off; default credentials impossible (first-run bootstrap token); only 443 exposed; PostgreSQL/Redis bound to internal network with auth; Redis `requirepass`/ACL; DB roles least-privilege (app, migrator, readonly); firewall deny-by-default; unattended security updates on host; SSH key-only; fail2ban or equivalent; time sync; disk encryption where available; admin endpoints not routed by the public proxy.

## 14. Traceability matrix (excerpt)
| Brief requirement (§17) | Section |
|---|---|
| Authentication/Authorization/RBAC | 1, 2 |
| Project isolation | 3 |
| Encrypted provider credentials, never to frontend | 4, 8 of doc 08 |
| Input/output validation, SQLi, XSS, CSRF, SSRF | 5, 6 |
| Worker isolation, network restrictions | 7 |
| Prompt injection defenses | 8 |
| Audit & log security | 10 |
| File upload validation, temp storage | 5 |
| Dependency & backup security | 11, 12 |
