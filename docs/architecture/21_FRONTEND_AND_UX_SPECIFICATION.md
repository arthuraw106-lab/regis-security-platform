# 21 — Frontend and UX Specification

**Status:** DRAFT v0.1. **Depends on:** 05 (D-09, D-10), 08, 09 §9, 11, 13–16, 18, 20, 22. Stack: Next.js (App Router) + TypeScript + Tailwind + Radix-based components; TanStack Query (server state); Zustand (ephemeral/live state); React Flow (workflow graph); a graph library for the knowledge explorer (selection pending, D-10 verification). **Browser never holds provider/Hermes secrets; all data via REGIS API/WS.**

## 1. Visual identity (cyberpunk, but operable)
- **Principles:** dark-first "terminal-ops" look, high information density, restrained neon accents used semantically (not decoratively), monospace for identifiers/code, proportional sans for prose. Visual drama (glow, scanlines, glitch) is limited to branding areas and **never** applied to data-dense tables, text blocks, or forms.
- **Design tokens** (CSS variables, light "high-readability" theme also provided): `--bg-0/1/2`, `--fg-0/1/muted`, `--accent-primary` (cyan), `--accent-secondary` (magenta), semantic: `--ok` (green), `--warn` (amber), `--danger` (red), `--info`, severity colors for findings, state colors for execution (queued/running/waiting/succeeded/failed/cancelled).
- **Accessibility floor:** WCAG 2.2 AA contrast for all text and UI components (automated check on token pairs in CI); never color-only status (icon + label); visible focus rings; full keyboard operation; `prefers-reduced-motion` disables animations; `prefers-contrast` respected; effects toggle ("Reduce effects") in settings.
- **Typography:** bundled local fonts (no third-party CDN); Latin UI font + monospace; Persian-capable font families for `fa` text (bundled, with fallback stack); numbers in tables tabular.
- **Density modes:** comfortable / compact.

## 2. Internationalization and RTL
- UI locales: `en` (LTR) and `fa` (RTL). Use CSS logical properties (`margin-inline-start`, etc.), `dir` on `<html>` per locale and **per-element `dir="auto"` / `<bdi>` for mixed-language content** (terms, code, identifiers inside Persian text). Code/identifiers/hashes always rendered LTR in an isolated span.
- Dates: ISO in tooltips; localized display (Jalali calendar option for `fa` — display only; storage UTC). Numerals: user preference for Persian vs Latin digits in UI chrome; **data values and IDs remain Latin**.
- Message catalogs (ICU format); no string concatenation; pluralization rules per locale; all backend `user_message` codes mapped to catalog keys.

## 3. Information architecture and routes
```
/                              Dashboard (org overview)
/projects                      Projects list
/projects/:pid                 Project home
  /overview                    summary, posture, recent activity
  /scope                       scope versions, approval, expiry
  /assets                      assets & repositories
  /assessments[/:aid]          assessment lifecycle view
  /tasks[/:tid]                tasks and runs
  /runs/:rid                   run workspace: graph + monitor + events
  /runs/:rid/nodes/:nid        node detail
  /findings[/:fid]             findings list/detail
  /approvals                   approval center (project)
  /reports[/:id]               reports
  /memory                      project memory
  /debug                       debugging console (project)
  /members, /settings
/agents[/:id]                  agent registry + version editor
/models                        providers, models, health, costs
/skills[/:id]                  skills & tools registry
/dictionary                    search-first dictionary
/dictionary/terms/:id          term page
/knowledge/graph               knowledge graph explorer
/knowledge/review              review queue
/vuln-intel                    vulnerability intelligence
/search                        global hybrid search
/analytics                     usage, cost, quality, posture
/audit                         audit log
/admin                         system health, users, org settings
/settings                      profile, preferences, security (MFA), API keys
```
Global shell: left nav (collapsible), top bar (org/project switcher, global search `⌘K`/`Ctrl+K`, notifications, approvals badge with pending count, theme/locale), content area, optional right "context drawer" (details, help). Breadcrumbs everywhere. Route guards driven by `/auth/session` permissions; unauthorized → 404-style screen.

## 4. State management and data flow
- **Server state:** TanStack Query with keys `[org, project, resource, params]`; mutations invalidate by key; `ETag/If-Match` conflicts show a "reload & merge" dialog.
- **Live state:** one `RealtimeClient` per project (doc 22) feeding a Zustand store `runsLive` (nodes/attempts/approvals reduced from events); components subscribe to selectors. Store is *derived* from snapshot + ordered events; it never becomes the source of truth.
- **Forms:** schema-driven (Zod generated from OpenAPI types); server validation errors mapped to fields.
- **Types:** TypeScript types generated from the OpenAPI spec in CI; contract test fails on drift (doc 25).
- **Security in UI:** no `dangerouslySetInnerHTML` for model/imported content; Markdown via sanitizing renderer; external links `noopener noreferrer`; CSP nonce support (doc 20 §6).

## 5. Key screens

### 5.1 Dashboard
KPIs (open findings by severity, running/queued runs, pending approvals, 7-day cost, provider health), "needs attention" feed (approvals waiting, failed runs, expiring scopes, stale knowledge flags), recent runs, quick actions (new project/task, search term). Every tile is a link with filters pre-applied.

### 5.2 Project workspace
Tabs per §3. Header shows scope status chip (Approved • expires in 12 d / Expired / None) — runs are disabled with a clear reason when scope is not valid.

### 5.3 Agent management
List with role, model, status (draft/approved/retired), last eval score. **Version editor**: sections mirror doc 09 §2 (identity, model with capability check, tools with access levels, memory/context policy, limits, schemas with live JSON-Schema validation, error/eval policy), validate button showing lint results, diff vs previous version, approve/retire (permission-gated), "clone from role template". Locked policy layer shown read-only.

### 5.4 Agent execution monitor (doc 09 §9)
Table/cards of active attempts: agent, role, task/node, assigned vs served model (mismatch badge), state chip, elapsed timer, tokens in/out/cached, cost estimate (labelled "est."), tool-call count, last event time, waiting-on, error summary, intermediate output preview (collapsible, redacted, truncated with "view full" permission). Filters: project, agent, state, model. Bulk actions: pause/cancel selected (permission-gated). Completed work list below with duration/cost/result links. Live updates via WS; stale-data indicator if disconnected.

### 5.5 Workflow visualizer
React Flow canvas, auto-layout (dagre/elk-style layered), nodes by kind (agent_step, tool_step, verification, aggregation, approval_gate, human_input) with state color + icon, agent & model badge, duration, error marker; edges = dependencies (dashed = optional). Interactions: pan/zoom/minimap, click node → side panel (attempts timeline, inputs/outputs validated artifacts, tool invocations, events, usage, diagnostics), filter by state/agent, collapse parallel groups, "follow live" mode, replay slider (re-render graph state at `seq` N using stored events). Approval gates show pending badge with direct "Review" action. Performance: virtualization for >200 nodes; layout computed off main thread.
**Reconnect/reconstruct:** on load fetch `/runs/{rid}/graph` (includes `asOfSeq`) → render → subscribe from `asOfSeq`; on reconnect resume with `lastSeq` or refetch on `snapshot_required` (doc 22).

### 5.6 Approval center
Queue (pending / mine / decided), each card: kind, project, requester (agent/attempt), **exact bound operation** (tool, params pretty-printed, target, scope version), risk notes, diff vs previously approved similar request, context summary, expiry countdown, Approve/Reject with mandatory note for reject/high-risk. Approve sends `operationHash`; if stale → clear "request changed — review again" state. Keyboard shortcuts for queue triage. Four-eyes rules displayed.

### 5.7 Findings
List (saved filters, bulk triage), detail with: status stepper (doc 15 lifecycle) with unmet-guard hints, severity/CVSS (vector editor with computed score), references with verified badge, evidence viewer (code excerpt with line numbers, snapshot hash), verification panel (producer vs verifier verdicts), review history (`finding_version`), related findings/duplicate suggestions, remediation, assignee/due date. AI-origin badge until human-reviewed.

### 5.8 Model/provider manager
Providers (health, breaker state, rate-limit usage), models table (capabilities, context, price estimates + `as of` date), credential set/rotate (write-only field, shows last4), agent assignments, **comparison runs** view (side-by-side outputs, schema validity, latency, cost), refusal/fallback event log.

### 5.9 Skills registry
Versions with state pipeline visualization (validating/testing/approval), permission diff, test report, health charts, activate/rollback.

### 5.10 Memory management / Debugging console / Reports / Analytics / Audit / Settings
As specified in docs 16 §8, 18 §5, and:
- **Reports:** section editor (Markdown with preview, sanitized), finding selection (only reviewed by default; unreviewed require explicit include + visible watermark), release approval flow, export PDF/MD/DOCX (server-side rendering).
- **Analytics:** cost/token by project/agent/model, latency percentiles, success/failure rates, refusal/fallback rates, finding trends (MTTR, open by severity), retrieval quality, agent eval scores.
- **Audit:** filterable table, export, chain-verification status badge.

## 6. Dictionary experience (search-first)
```
┌──────────────────────────────────────────────────────────────────┐
│ [ Search term, CWE-89, ‘تزریق SQL’ …              ] [EN|FA] [⌘K] │
│ Filters: Category ▾  Kind ▾  Status ▾  Source ▾                 │
├───────────────────────────┬──────────────────────────────────────┤
│ Results (hybrid ranked)   │ Preview pane                         │
│ ● SQL injection  CWE-89   │ SQL injection  |  تزریق SQL          │
│   Published • verified ✓  │ Short definition …                   │
│ ○ Blind SQLi …            │ Related: CWE-89 • CAPEC-66 • OWASP.. │
└───────────────────────────┴──────────────────────────────────────┘
```
- Instant results (debounced), highlights, language toggle changes display language of results and **also** query normalization (but auto-detect works without toggling); typo/transliteration tolerant; identifier queries jump to exact match.
- **Term page:** title block (preferred en/fa + alternatives chips + abbreviations), trust badge (Published/AI-assisted draft/Deprecated; verified date; reviewers), tabs: *Overview* (original definition with attribution **visually separated** from Persian explanation, technical explanation, practical context, examples), *Relations* (grouped lists: parent/child, related weaknesses, vulnerabilities, standards, tools; mini graph with "open in explorer"), *References* (source, locator, reliability, last verified, link status), *History* (versions, diff viewer, who/when/why), *Discussion/Suggest edit*. Outdated/conflict banners when flagged.
- **Suggest addition/edit:** structured form (en term, fa term + alternatives, definitions, references required) → submits candidate → shows review status; AI-assist button ("draft with sources") produces a clearly labeled AI draft that the user must edit and source-check before submit.
- **Review queue** (reviewers): task list by kind/age, side-by-side diff vs current, source viewer, checklist (source verified, translation checked, duplicates considered), decisions with notes; duplicate-merge assistant with similarity evidence.
- **Knowledge graph explorer:** focus node + expand-on-demand (depth ≤ 3), legend by kind, edge style by confidence (suggested = dashed), filters by relation type, path-finder between two concepts, truncation notice, export as image/JSON; accessible alternative (tree/list view) for screen readers.

## 7. Error, loading, empty and offline states
Skeletons for lists/graphs; progressive display; every error shows plain-language message + `requestId` + retry/where-to-get-help; WS offline banner with auto-retry; optimistic UI only for reversible, non-security actions (never for approvals or state transitions: wait for server).

## 8. Performance and quality targets (initial, to be validated)
LCP ≤ 2.5 s on dashboard (broadband), interaction latency ≤ 100 ms for local UI actions, workflow view usable at 500 nodes, dictionary search results ≤ 300 ms p95 server-side. Code-splitting per route; images/fonts local.

## 9. Frontend testing (doc 25 excerpt)
Component tests (states, a11y with axe), route/permission guard tests, WS reducer tests (ordering, duplicates, gaps → snapshot, reconnect), visual regression for key screens in both themes and both directions (LTR/RTL), E2E flows (login → project → scope approval → run → approval → finding review → report), XSS tests with hostile model/document content, bidi/Persian rendering snapshot tests.

## 10. Acceptance criteria (excerpt)
- All screens operable by keyboard only; axe automated checks show 0 critical violations.
- Token-pair contrast test passes AA for both themes.
- Hostile content (`<script>`, `javascript:` links, bidi-override characters, huge strings) in agent output, term definitions and findings renders inert.
- After simulated WS drop for 10 min mid-run, the visualizer converges to the same state as a fresh load (state-equality test).
- Persian/English mixed term strings render with correct directionality in tables, headers and the graph labels.
