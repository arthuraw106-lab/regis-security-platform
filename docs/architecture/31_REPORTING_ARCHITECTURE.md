# 31 — Reporting Architecture

**Status:** DRAFT v0.1. **Depends on:** 07 §9 (`report`, `report_section`), 08 §3.9, 12, 15, 17 (`report.draft_section`), 20 §5–6, 21 §5.10. Reports are *human-released artifacts*: agents may draft; humans review and release.

## 1. Report types (templates)
| Template | Audience | Main content |
|---|---|---|
| `assessment_technical` | engineers | scope, methodology, findings with evidence, remediation steps, appendices |
| `assessment_executive` | leadership | summary, risk overview, posture, top actions, limitations |
| `dependency_sbom` (V1) | engineering/compliance | component inventory, advisories, prioritization |
| `threat_model` (V1) | architects | assets, boundaries, flows, threats, mitigations |
| `knowledge_brief` | analysts | vulnerability-intel/term brief with citations |
| `posture_trend` (V1) | leads | metrics over time from `posture_snapshot` |
Templates are versioned data (`schemas/reports/*.json` + section definitions); custom templates require `report.create` and are validated (no scripts, no remote includes).

## 2. Lifecycle
`draft → in_review → approved → released → (withdrawn)`. 
1. **Draft:** user selects an assessment/finding set; `finding_selection` stores ids and `include_unreviewed`. By default only findings in `triaged`, `in_remediation`, `remediated`, `closed_verified`, `accepted_risk` (with approval) are included; `ai_proposed`/`pending_verification`/`disputed` require explicit inclusion and are rendered with a visible **"Unreviewed — not confirmed"** watermark/label.
2. **Section generation:** deterministic sections (scope, inventory, finding tables, statistics) are rendered by code from DB; narrative sections (executive summary, methodology wording, remediation prose) may be drafted by a Report-Generator agent via `report.draft_section` (write-class, draft only). Agent text is marked `generated_by=agent` until a human edits/approves it; every factual statement about findings must be generated from structured data or cite finding ids (the renderer validates that cited ids exist and belong to the selection).
3. **In review:** reviewer(s) with `finding.review`/`report.create` comment and edit; changes create `report_section` versions.
4. **Approval & release:** an `ApprovalRequest(kind=report_release)` bound to `(report_id, version_no, content_hash, finding_selection_hash, scope_id)`; requires `report.release`; four-eyes if policy. Any edit after approval invalidates it. Release freezes the version (immutable), stamps `released_at/by`, writes audit, and produces export artifacts.
5. **Withdrawn:** release can be withdrawn with reason; exports remain but are labeled withdrawn in the registry; downstream distribution is outside REGIS.

## 3. Mandatory content rules
- **Limitations section (always present, not removable):** assessed assets and snapshot hashes, scope version and dates, methods used (analyzers + agent versions + models), what was **not** assessed, statement that automated and AI-assisted analysis can miss issues and that absence of findings is not proof of absence of vulnerabilities (doc 19 AI3), data sources and their dates.
- **Provenance footer:** REGIS version, agent/skill versions, model names, analyzer versions, generation time, content hash.
- **Cost/usage** is *not* included unless the template requests it; if included it is labeled as estimate.
- **Confidentiality marking** from project data classification; license/redistribution rules for knowledge excerpts (doc 13 §5): quoted standard text limited to what the source license allows, otherwise links/identifiers.
- Persian reports: RTL layout, mixed-direction handling, Persian-capable fonts embedded in PDF; terms rendered as "Persian (English)" at first use.

## 4. Rendering and export
- **Source of truth:** structured data + Markdown sections in PostgreSQL.
- **Renderer:** server-side worker (`report_worker`) converts to HTML via a sanitizing Markdown pipeline (no raw HTML, no remote resources, no scripts) then to **PDF** using a headless renderer **inside the toolrunner sandbox with no network** (renderer choice to verify — R-31-01: must support RTL/Persian shaping and embedded fonts); **Markdown** export is the canonical text form; **DOCX** export (V1) via a vetted library (to verify), with the same sanitization and a style template.
- Export artifacts are stored in the evidence/object store under project-scoped keys, with `sha256`, and linked in `report.export_refs`; downloads go through authenticated endpoints with `Content-Disposition: attachment`; signed short-lived URLs are not used in v1.
- Evidence in reports: excerpts only (redacted, size-capped, from `evidence.excerpt`); no raw secrets; screenshot/binary evidence included only if sensitivity allows and the template permits.
- Deterministic builds: same version + same data ⇒ same content hash (timestamps in a separate provenance block) so tampering/regression is detectable.

## 5. Security
Authorization per report/project; release approvals audited; exports watermarked with project and release id; unreleased drafts visible only to permitted roles; HTML/Markdown sanitization tests (XSS corpus); renderer sandbox tests (no network, resource limits, timeout); prompt-injection: agent-drafted narrative is treated as untrusted text (sanitized, validated references, human review) and cannot add findings or change statuses.

## 6. API (doc 08 §3.9) and UI (doc 21 §5.10)
Endpoints: create, list/detail, patch section, release, export. UI: finding selection with status filters and "include unreviewed" confirmation, section editor with preview (sanitized), review comments, release approval flow, export buttons, version history/diff.

## 7. Tests / acceptance
- Default selection excludes unreviewed findings; including them adds watermark (AC-FND-09).
- Cited finding id not in selection → renderer rejects.
- Edit after approval invalidates approval; release immutable.
- Limitations section cannot be deleted by API or template.
- PDF renderer sandbox has no network; Persian text renders with correct shaping/direction (visual snapshot).
- Same inputs produce identical content hash.
- XSS/injection corpus in finding text/evidence renders inert in HTML/PDF/DOCX.
