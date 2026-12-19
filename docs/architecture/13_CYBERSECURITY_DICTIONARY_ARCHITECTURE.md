# 13 — Cybersecurity Dictionary Architecture

**Status:** DRAFT v0.1. Provides the field-level schema for the dictionary/knowledge tables (merged into doc 07 Part 2). **Principle:** AI-generated content is never trusted knowledge automatically; every published entry has source attribution, version history, and human review.

## 1. Model overview
A **Concept** is language-independent (e.g., "SQL injection"). Concepts have **Terms** in each language (English, Persian; alternatives allowed), **Definitions** (original source definition, Persian explanation, technical explanation, practical context), **Relationships** to other concepts, **References** to sources, and a **Version** history. This avoids duplicating a concept per language and keeps the graph coherent.

```mermaid
erDiagram
  knowledge_concept ||--o{ concept_term : has
  knowledge_concept ||--o{ concept_version : versions
  knowledge_concept ||--o{ concept_relationship : from
  knowledge_concept ||--o{ concept_reference : cites
  knowledge_source ||--o{ concept_reference : supports
  concept_version ||--o{ review_task : reviewed_by
  knowledge_concept ||--o{ concept_tag : tagged
```

## 2. Tables (field level)

Common: `id uuid PK`, `created_at`, `updated_at`. Dictionary data is **org-level shared knowledge** (`org_id` set; `scope text CHECK IN ('global_curated','org_private')`). Project-private notes live in memory (doc 16), not here.

### `knowledge_source`
`org_id`, `kind text CHECK IN ('cve','cwe','capec','attack','owasp','nist','cisa','iso27001','rfc','vendor_advisory','official_doc','book_paper','internal','other')`, `title text NOT NULL`, `publisher text`, `url text`, `identifier text` (e.g., `CWE-89`), `published_at date NULL`, `retrieved_at timestamptz`, `last_verified_at timestamptz`, `content_sha256 bytea` (snapshot hash), `snapshot_ref text NULL` (stored only if license allows), `license text` (SPDX id or free text), `redistribution_allowed bool NOT NULL DEFAULT false`, `reliability text CHECK IN ('authoritative','reputable','community','unverified')`, `status text CHECK IN ('active','superseded','retired')`. UNIQUE `(org_id,kind,identifier)` where identifier not null. Index `(kind)`, `(last_verified_at)`.

### `knowledge_concept`
`org_id`, `scope`, `slug text NOT NULL` (stable ASCII key), `category text` (from controlled list: general, appsec, network, cloud, os, crypto, ssdlc, vuln_research, architecture, defensive, forensics, standards, frameworks, tools, protocols, threat_intel, risk, iam, devsecops, ai_security), `concept_kind text CHECK IN ('term','weakness','vulnerability','attack_pattern','technique','control','standard','tool','protocol','framework','practice')`, `external_ids jsonb` (`{"cwe":"CWE-89","capec":"CAPEC-66"}`), `current_version_id FK`, `status text CHECK IN ('candidate','in_review','published','deprecated','rejected')`, `origin text CHECK IN ('human','import','ai_draft')`, `canonical_key text NOT NULL` (normalized English term, see §4). UNIQUE `(org_id,slug)`; partial unique `(org_id,canonical_key) WHERE status IN ('published','in_review')` to block silent duplicates.

### `concept_term`
`concept_id FK`, `lang text CHECK IN ('en','fa')`, `text text NOT NULL`, `text_normalized text NOT NULL`, `kind text CHECK IN ('preferred','alternative','abbreviation','transliteration','deprecated')`, `usage_note text`, `source_id FK NULL`. UNIQUE `(concept_id,lang,text_normalized)`. Indexes: GIN trigram on `text_normalized`; btree `(lang,text_normalized)`. At most one `preferred` per `(concept_id,lang)` (partial unique).

### `concept_version` (immutable content)
`concept_id`, `version_no int`, `original_definition text` (verbatim from source, short, attributed; omitted when license forbids → store paraphrase + link), `original_definition_source_id FK NULL`, `explanation_en text`, `explanation_fa text`, `technical_explanation text`, `practical_context text`, `examples jsonb`, `change_summary text`, `created_by_kind text CHECK IN ('user','import','agent')`, `created_by_id`, `status text CHECK IN ('draft','submitted','approved','rejected','superseded')`, `approved_at`, `content_hash bytea`. UNIQUE `(concept_id,version_no)`. Approved versions never mutate.

### `concept_relationship`
`from_concept_id`, `to_concept_id`, `rel_type text CHECK IN ('parent_of','instance_of','related_to','mitigated_by','exploits_weakness','affects','mapped_to','detected_by','requires','supersedes','translation_variant_of')`, `directed bool`, `source_id FK NULL`, `confidence text CHECK IN ('authoritative','curated','suggested')`, `status text CHECK IN ('suggested','approved','rejected')`, `created_by_kind`, `reviewed_by`. UNIQUE `(from_concept_id,to_concept_id,rel_type)`; CHECK `from <> to`; `parent_of`/`supersedes` acyclicity validated by service (recursive CTE check) at approval. Indexes both directions.

### `concept_reference`
`concept_version_id FK`, `source_id FK`, `locator text` (section/anchor), `support text CHECK IN ('definition','explanation','example','standard_mapping','other')`, `quote_hash bytea NULL`. A version **requires ≥ 1 reference** with `reliability ∈ {authoritative, reputable}` to be approvable unless category policy waives (e.g., purely linguistic variants, with reviewer note).

### `concept_tag`
`concept_id`, `tag text` (controlled + free tags), PK `(concept_id,tag)`.

### `review_task`
`concept_version_id NULL`, `relationship_id NULL`, `kind text CHECK IN ('new_concept','edit','translation','relationship','duplicate_merge','conflict','outdated_check')`, `state text CHECK IN ('open','claimed','changes_requested','approved','rejected','escalated')`, `assigned_to`, `required_roles text[]` (e.g., `{technical_reviewer}`, `{technical_reviewer,linguistic_reviewer}` for new Persian text), `opened_by_kind`, `due_at`, `decision_note`, `decided_by`, `decided_at`. Index `(state,kind)`.

### `knowledge_flag`
`concept_id`, `kind text CHECK IN ('possible_duplicate','conflicting_definition','outdated','broken_reference','license_issue')`, `details jsonb`, `state text CHECK IN ('open','resolved','dismissed')`, `detected_by text`, `detected_at`. Drives review tasks.

(`embedding` rows for concept text are specified in doc 14.)

## 3. Lifecycle and trust model
```mermaid
stateDiagram-v2
  [*] --> candidate: human suggestion / import / ai_draft
  candidate --> in_review: submitted (validation passed)
  in_review --> candidate: changes requested
  in_review --> published: required reviewers approve
  in_review --> rejected
  published --> in_review: edit proposed (new version draft)
  published --> deprecated: superseded or retired
```
Rules:
1. **Trust is a property of approved versions only.** Retrieval for agents (`knowledge.lookup`) returns published content by default; candidates only on an explicit `include_unreviewed` flag and always labeled.
2. **AI drafts:** `origin=ai_draft`; must cite ≥ 1 resolvable source; flagged "AI-assisted" in UI permanently in version history; approval requires a human technical reviewer who verifies citations against the source (checklist stored in the review task). Agents cannot approve, edit approved versions, or alter relationships directly.
3. **Persian content:** new Persian explanations need a linguistic reviewer in addition to technical review (configurable).
4. **Imports** (CWE, CAPEC, ATT&CK, etc.) arrive as `origin=import`, auto-validated structurally, **published only after sampling/bulk review policy** (e.g., authoritative sources with checksum-verified snapshots may auto-publish *identifiers and short metadata*, while explanations stay candidate).
5. Version history is append-only; diffs shown in UI; rollback = new version that copies an earlier one.

## 4. Normalization, duplicate and conflict detection
- **Canonical key:** lowercase, Unicode NFKC, strip punctuation/hyphen variants, expand common abbreviations via a curated table (`xss` ↔ `cross-site scripting`), singularize; for external-id concepts, `external_ids` is the strongest identity.
- **Persian normalization (index + query):** unify Arabic/Persian letter variants (ي→ی, ك→ک), normalize digits (Persian/Arabic-Indic → ASCII for matching), handle ZWNJ (half-space): store forms with and without, remove tatweel and diacritics for matching, NFKC; keep the original text for display.
- **Duplicate detection** (job on submit and nightly): (1) exact `canonical_key` or shared `external_ids`; (2) trigram similarity ≥ τ₁ on preferred terms; (3) embedding similarity ≥ τ₂ on definition text; thresholds tuned on a labeled set (initial τ₁=0.8, τ₂=0.88 are *starting guesses to be calibrated*, not facts). Output `knowledge_flag(possible_duplicate)` + review task offering merge (creates `translation_variant_of`/`supersedes` or merges terms into one concept with version record).
- **Conflict detection:** same concept, differing authoritative definitions/mappings across sources (e.g., CWE parent mismatch between imports); different `external_ids` for the same canonical key; conflicting Persian translations for the same English term. LLM may *summarize* a conflict for the reviewer but the flag is raised by deterministic rules/similarity first.
- **Outdated detection:** `last_verified_at` older than category TTL (e.g., 12 months general, 3 months for vulnerability/advisory content), source `status=superseded`, source URL check failures (HTTP status stored), version-bump of standards (CWE/ATT&CK release imports mark changed/removed ids). Produces `outdated_check` tasks; outdated concepts display a banner and stay searchable.

## 5. Sources and licensing
Per source: record license and `redistribution_allowed`. When false: store only identifier, title, short factual metadata, hashes and the link; explanations must be original/paraphrased. Ingestion respects robots/terms; fetch through egress proxy (doc 20 §5). **Open question Q-06:** confirm which sources and which licenses apply before ingesting bulk content.

Seed source families (identifiers only, licenses to be verified per source): CVE, CWE, CVSS (specification), OWASP projects, MITRE ATT&CK, CAPEC, NIST publications, CISA advisories/KEV-type catalogs, ISO/IEC 27001 (paid standard — **link/identifier only, no text**), relevant RFCs, vendor advisories, official product docs.

## 6. Search and UX contract (details in docs 14, 21)
- Search-first; query in en/fa, auto language detect, transliteration-aware; filters: category, kind, status, source, standard id.
- Term page: preferred terms (en/fa) with alternatives, definitions (original vs explanation clearly separated), related concepts (parents/children/related weaknesses/vulns/standards/tools), references with verification dates, version history/diff, "suggest edit", review status badge ("Published • verified 2026-11-12", "AI-assisted draft • unreviewed").
- Suggestion flow: any permitted user → candidate → review queue (technical, linguistic).

## 7. API mapping (doc 08 ◐)
`GET /dictionary/terms?q&lang&category&status`, `GET /dictionary/terms/{id}` (returns concept with terms, current approved version, relations, references, `lastVerifiedAt`, `reviewStatus`), `/versions`, `/suggestions`, `/review-queue`, `/review-queue/{id}/decide`, `/knowledge/duplicates`. Responses include `trust: {status, origin, reviewedBy, approvedAt}`.

## 8. Acceptance criteria (excerpt)
- An `ai_draft` concept without a resolvable source cannot be submitted; without human approval it never appears in default agent lookups.
- Two concepts with the same `external_ids.cwe` cannot both be published.
- Normalization test: "ك/ي" variants, ZWNJ variants and Persian digits retrieve the same concept; recall tests on a labeled Persian query set meet the target defined in doc 25 (initial target: recall@5 ≥ 0.9 on curated set — to be validated).
- Editing a published concept creates a new version; the old approved version remains retrievable and diffable.
- Source with `redistribution_allowed=false` never has its full text stored (test inspects storage).
