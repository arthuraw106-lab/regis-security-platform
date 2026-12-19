# 14 — Knowledge Graph and RAG Architecture

**Status:** DRAFT v0.1. **Depends on:** 05 (D-05–D-07), 07, 13. **Unverified items:** pgvector index types/limits on the chosen version, embedding model choice (API-based, per brief — provider and dimension TBD), Persian retrieval quality.

## 1. Retrieval domains and isolation
| Corpus | Visibility | Trust | Notes |
|---|---|---|---|
| Curated knowledge (concepts, sources) | org-wide | published = trusted, candidates labeled | doc 13 |
| Project memory & project documents | **project-private** | derived/untrusted | doc 16; never mixed across projects |
| Findings & evidence excerpts | project-private | per finding status | searchable by humans and agents with permission |
| Vulnerability references (CVE/CWE/…) | org-wide | authoritative metadata | doc 15 §6 |

Retrieval API requires a `RetrievalContext{org_id, project_id?, principal, allowed_corpora}`. **Project filter is applied in the SQL `WHERE` before ranking** (not post-filtered) so private content cannot influence scores for other projects and cannot leak through ranking side effects.

## 2. Knowledge graph
**Storage:** relational (`knowledge_concept`, `concept_relationship`, plus project-level `finding_reference`), traversed with recursive CTEs (D-07). **Edge governance:** only `approved` relationships are traversed by default; `suggested` edges appear in explorer with a distinct style and never feed agent context unless requested.

**Query primitives (service layer):**
- `neighbors(concept_id, rel_types, direction, depth<=3, limit)` → subgraph with per-edge provenance.
- `path(a, b, max_depth=4)` → shortest explanatory path (e.g., CVE → CWE → CAPEC → ATT&CK technique → mitigation control).
- `ancestors/descendants` for `parent_of`/`instance_of` hierarchies.
- `expand_for_retrieval(seed_concepts, budget)` → bounded set of related concepts for RAG context (1–2 hops, weighted by relationship type and confidence).
Guardrails: depth/size caps, cycle-safe CTE (`UNION` with visited path array), statement timeout; large-graph rendering is server-side limited and paginated by "expand node" calls.

**Explorer data contract (UI, doc 21):** `{nodes:[{id,label_en,label_fa,kind,status}], edges:[{from,to,type,confidence,sourceId}], truncated:bool}`.

**Scale trigger:** if p95 `neighbors(depth=2)` exceeds the target (initial: 150 ms) at the real data size, evaluate a dedicated graph store (D-07 alternatives).

## 2b. Embeddings
### `embedding` (spec for 07 Part 2)
`id`, `org_id`, `project_id NULL` (NULL = org-level corpus), `owner_kind text CHECK IN ('concept_version','finding','memory_record','document_chunk','evidence')`, `owner_id uuid`, `chunk_no int`, `content_hash bytea` (of the embedded text), `embedding_model text NOT NULL`, `dimension int NOT NULL`, `vector vector(N)` (N fixed per index/table partition), `lang text`, `status text CHECK IN ('current','stale','deleted')`, `created_at`. UNIQUE `(owner_kind,owner_id,chunk_no,embedding_model)`. Indexes: ANN index on `vector` (type per pgvector verification — HNSW vs IVFFlat is **decided by benchmark**, not assumed) with **partial indexes or table partitioning by `project_id` class** if filtered ANN recall is poor; btree `(org_id,project_id,owner_kind)`.
- Embeddings are derived data: regenerable from source rows; re-embedding job triggered by model change or `content_hash` change; old rows marked `stale` until replaced; queries use only `current` rows of one model/dimension (never mix dimensions).
- Embedding calls go through the Gateway (provider-agnostic; cost-tracked). Content sent for embedding obeys project data-classification/provider allowlists.

## 3. Ingestion and chunking
Pipeline: fetch/snapshot → parse (HTML/PDF/Markdown/text; sandboxed parsers, size limits) → clean → language detect (en/fa/mixed) → chunk → embed → index. Chunking: structure-aware (headings/sections), target 300–600 tokens with small overlap — *starting heuristic to be tuned by retrieval evaluation*; dictionary concepts embed per-field (definition, explanation_en, explanation_fa) so a Persian query can match Persian text directly. Each chunk stores `source_id`, locator, `lang`, `trust`, `published_at`, `last_verified_at`.

## 4. Hybrid retrieval pipeline
```mermaid
flowchart LR
  Q[Query + context] --> N[Normalize + lang detect + expand abbreviations]
  N --> L[Lexical: FTS + trigram]
  N --> V[Vector search]
  N --> X[Exact-id lookup: CVE/CWE/CAPEC/T-ids]
  L --> F[Fusion RRF]
  V --> F
  X --> F
  F --> G[Graph expansion: related concepts]
  G --> R[Optional rerank]
  R --> C[Cite + trust labels + budget trim]
```
1. **Normalization:** same Persian normalization as indexing (doc 13 §4); identifier regexes (`CVE-YYYY-NNNN+`, `CWE-n`, `CAPEC-n`, `T####(.###)`) route to exact lookup with highest priority.
2. **Lexical:** PostgreSQL FTS (`simple` config + normalized text) and trigram for typos/transliteration; separate columns/indexes for en and fa.
3. **Vector:** top-k by cosine within filter; query embedded via Gateway; cross-lingual matching relies on the multilingual embedding model (**needs evaluation: Persian↔English recall**).
4. **Fusion:** Reciprocal Rank Fusion (`score = Σ 1/(k+rank_i)`, k≈60 as a documented default) with per-source weights (authoritative > curated > candidate > project memory) applied afterwards.
5. **Graph expansion:** add 1-hop approved neighbors of top concept hits (bounded), tagged `via_relationship`.
6. **Rerank (optional, off by default):** LLM or cross-encoder rerank behind a feature flag with cost accounting.
7. **Result packaging:** each item `{id, kind, title(en/fa), snippet, score, trust{status,origin,verifiedAt}, citations[{sourceId,url,locator}], matchedVia}`; trimmed to caller's token budget with a deterministic policy (higher trust first).

## 5. RAG for agents and users
- **Agent access** only through the `knowledge.lookup` / `memory.query` MCP tools (doc 17) → same retrieval service, same isolation, results returned as `untrusted-but-curated` with provenance; unreviewed items excluded by default.
- **Grounded answering contract:** answers that rely on retrieved material must cite item ids; a post-check verifies that every cited id exists in the retrieval set and the claim text overlaps its snippet (lightweight lexical/embedding support check). Failures downgrade the answer to "unsupported claims flagged" instead of silently passing. Citations are REGIS ids + external source links, never model-invented URLs (URLs not present in `knowledge_source` are stripped).
- **Freshness:** results carry `lastVerifiedAt`; outdated flag surfaced; time-sensitive vuln data prefers newest verified source version.
- **No auto-learning:** retrieval never writes to trusted knowledge. Newly derived insights go to memory candidates or dictionary suggestions (review queues).

## 6. Evaluation (feeds doc 25/27)
- Labeled query sets: (a) English concept lookup, (b) Persian concept lookup incl. ZWNJ/letter variants and transliterated English terms, (c) identifier queries, (d) relationship questions ("which CWE relates to X"), (e) negative queries (no answer exists), (f) isolation probes.
- Metrics: recall@k, MRR, nDCG@10, exact-id hit rate (must be 100%), latency p50/p95, citation validity rate (must be 100% resolvable), unsupported-claim rate, cross-project leakage count (**must be 0**).
- Targets are *initial hypotheses to calibrate* (e.g., recall@5 ≥ 0.9 on curated sets; hybrid beats lexical-only and vector-only on the same set — if not, simplify).
- Regression gate: retrieval changes (chunking, model, weights) must not reduce metrics beyond tolerance.

## 7. Operations
Index maintenance jobs (re-embed, vacuum/analyze, reindex), index health metrics (recall probe on a canary set), backup includes embeddings but they are rebuildable. Slow-query logging; statement timeouts for retrieval queries.

## 8. Acceptance criteria (excerpt)
- Two projects with identical documents: queries as project A never return project B items (vector, FTS, graph, citation lookups) — T-ISO-vec.
- Exact-id queries return the right concept at rank 1 in 100% of the test set.
- A model-invented URL/citation in an answer is stripped or flagged by the citation validator.
- Changing the embedding model marks old rows stale and queries never mix dimensions.
- Candidate (unreviewed) concepts are absent from default agent retrieval.
