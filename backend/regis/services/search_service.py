"""Hybrid Search Service: keyword + semantic search with citation validation."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from regis.api.schemas import CitationValidationResult as SchemaCitationValidationResult
from regis.db.models import (
    ConceptReference,
    ConceptTerm,
    ConceptVersion,
    Embedding,
    KnowledgeConcept,
    KnowledgeSource,
    Organization,
)

logger = logging.getLogger(__name__)


@dataclass
class SearchResult:
    """Unified search result item."""
    concept_id: UUID
    slug: str
    concept_kind: str
    category: str | None
    scope: str
    status: str
    matched_term: str | None
    term_lang: str | None
    term_kind: str | None
    score: float
    search_type: str  # "keyword", "semantic", "hybrid"
    version_id: UUID | None = None
    citations: list[dict[str, Any]] | None = None


class HybridSearchService:
    """Hybrid search combining keyword (trigram) and semantic (pgvector) search."""

    def __init__(
        self,
        db: AsyncSession,
        keyword_weight: float = 0.4,
        semantic_weight: float = 0.6,
        min_keyword_score: float = 0.1,
        min_semantic_score: float = 0.0,
        fusion_method: str = "rrf",  # "rrf" or "weighted"
        rrf_k: int = 60,
    ):
        self.db = db
        self.keyword_weight = keyword_weight
        self.semantic_weight = semantic_weight
        self.min_keyword_score = min_keyword_score
        self.min_semantic_score = min_semantic_score
        self.fusion_method = fusion_method
        self.rrf_k = rrf_k

    async def search(
        self,
        query: str,
        org_id: UUID,
        *,
        lang: str = "en",
        concept_kind: str | None = None,
        category: str | None = None,
        scope: str | None = None,
        status: str = "published",
        page: int = 1,
        page_size: int = 20,
        include_citations: bool = True,
        embedding_model: str | None = None,
    ) -> tuple[list[SearchResult], int]:
        """
        Execute hybrid search.

        Returns (results, total_count)
        """
        # Generate query embedding if semantic search is enabled
        query_embedding = None
        if self.semantic_weight > 0 and embedding_model:
            query_embedding = await self._get_query_embedding(query, embedding_model)

        # Run both searches in parallel
        keyword_results = await self._keyword_search(
            query, org_id, lang, concept_kind, category, scope, status,
            limit=page_size * 3  # Get more for fusion
        ) if self.keyword_weight > 0 else []

        semantic_results = await self._semantic_search(
            query_embedding, org_id, concept_kind, category, scope, status,
            limit=page_size * 3
        ) if query_embedding is not None and self.semantic_weight > 0 else []

        # Fuse results
        fused_results = self._fuse_results(keyword_results, semantic_results)

        # Apply pagination
        total = len(fused_results)
        start = (page - 1) * page_size
        end = start + page_size
        paged_results = fused_results[start:end]

        # Enrich with citations if requested
        if include_citations and paged_results:
            await self._enrich_with_citations(paged_results)

        return paged_results, total

    async def _keyword_search(
        self,
        query: str,
        org_id: UUID,
        lang: str,
        concept_kind: str | None,
        category: str | None,
        scope: str | None,
        status: str,
        limit: int,
    ) -> list[SearchResult]:
        """Full-text + trigram keyword search on concept terms."""
        # Check if we're using SQLite (for tests) and use compatible queries
        dialect_name = self.db.bind.dialect.name if self.db.bind else "postgresql"
        is_sqlite = dialect_name == "sqlite"

        conditions = [
            "kc.org_id = :org_id",
            "kc.status = :status",
            "ct.lang = :lang",
        ]
        params: dict[str, Any] = {
            "org_id": org_id.hex if hasattr(org_id, "hex") else str(org_id).replace("-", ""),
            "status": status,
            "lang": lang,
            "query": query,
        }

        if concept_kind:
            conditions.append("kc.concept_kind = :concept_kind")
            params["concept_kind"] = concept_kind
        if category:
            conditions.append("kc.category = :category")
            params["category"] = category
        if scope:
            conditions.append("kc.scope = :scope")
            params["scope"] = scope

        where_clause = " AND ".join(conditions)

        if is_sqlite:
            # SQLite-compatible search using LIKE
            sql = text(f"""
                SELECT
                    kc.id as concept_id,
                    kc.slug,
                    kc.concept_kind,
                    kc.category,
                    kc.scope,
                    kc.status,
                    ct.text as matched_term,
                    ct.lang as term_lang,
                    ct.kind as term_kind,
                    CASE
                        WHEN lower(ct.text_normalized) LIKE lower(:like_query) THEN 1.0
                        ELSE 0.5
                    END as score
                FROM knowledge_concepts kc
                JOIN concept_terms ct ON ct.concept_id = kc.id
                WHERE {where_clause}
                AND lower(ct.text_normalized) LIKE lower(:like_query)
                ORDER BY score DESC, kc.slug
                LIMIT :limit
            """)
            params["like_query"] = f"%{query.lower()}%"
            params["limit"] = limit
        else:
            # PostgreSQL full-text + trigram search
            sql = text(f"""
                SELECT
                    kc.id as concept_id,
                    kc.slug,
                    kc.concept_kind,
                    kc.category,
                    kc.scope,
                    kc.status,
                    ct.text as matched_term,
                    ct.lang as term_lang,
                    ct.kind as term_kind,
                    GREATEST(
                        similarity(ct.text_normalized, :query),
                        CASE WHEN to_tsvector('simple', ct.text_normalized) @@ plainto_tsquery('simple', :query)
                             THEN 0.8 ELSE 0 END
                    ) as score
                FROM knowledge_concepts kc
                JOIN concept_terms ct ON ct.concept_id = kc.id
                WHERE {where_clause}
                AND (
                    similarity(ct.text_normalized, :query) >= :min_score
                    OR to_tsvector('simple', ct.text_normalized) @@ plainto_tsquery('simple', :query)
                )
                ORDER BY score DESC, kc.slug
                LIMIT :limit
            """)
            params["min_score"] = self.min_keyword_score
            params["limit"] = limit

        result = await self.db.execute(sql, params)

        rows = result.all()
        print(f"DEBUG: Keyword search found {len(rows)} results for query '{query}'")
        for row in rows:
            print(f"DEBUG:   Result: concept_id={row.concept_id}, slug={row.slug}, score={row.score}")

        return [
            SearchResult(
                concept_id=row.concept_id,
                slug=row.slug,
                concept_kind=row.concept_kind,
                category=row.category,
                scope=row.scope,
                status=row.status,
                matched_term=row.matched_term,
                term_lang=row.term_lang,
                term_kind=row.term_kind,
                score=float(row.score),
                search_type="keyword",
            )
            for row in rows
        ]

    async def _semantic_search(
        self,
        query_embedding: list[float],
        org_id: UUID,
        concept_kind: str | None,
        category: str | None,
        scope: str | None,
        status: str,
        limit: int,
    ) -> list[SearchResult]:
        """Vector similarity search using pgvector HNSW index."""
        import os
        provider_type = os.getenv("EMBEDDING_PROVIDER", "openai").lower()
        model_name = os.getenv("LOCAL_EMBEDDING_MODEL", "all-MiniLM-L6-v2") if provider_type == "local" else os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-large")
        
        # Convert embedding to pgvector string format
        query_emb_str = "[" + ",".join(str(x) for x in query_embedding) + "]"
        
        conditions = ["kc.org_id = :org_id", "kc.status = :status", "e.embedding_model = :model", "e.owner_kind = :owner_kind"]
        params: dict[str, Any] = {
            "org_id": str(org_id),
            "status": status,
            "model": model_name,
            "owner_kind": "concept_version",
            "query_embedding": query_emb_str,
            "min_score": self.min_semantic_score,
            "limit": limit,
        }

        if concept_kind:
            conditions.append("kc.concept_kind = :concept_kind")
            params["concept_kind"] = concept_kind
        if category:
            conditions.append("kc.category = :category")
            params["category"] = category
        if scope:
            conditions.append("kc.scope = :scope")
            params["scope"] = scope

        where_clause = " AND ".join(conditions)

        sql = text(f"""
            SELECT
                kc.id as concept_id,
                kc.slug,
                kc.concept_kind,
                kc.category,
                kc.scope,
                kc.status,
                cv.id as version_id,
                1 - (e.vector <=> :query_embedding) as score
            FROM knowledge_concepts kc
            JOIN concept_versions cv ON cv.concept_id = kc.id
            JOIN embeddings e ON e.owner_id = cv.id AND e.owner_kind = 'concept_version'
            WHERE {where_clause}
            AND cv.status = 'approved'
            AND e.vector <=> :query_embedding < (1 - :min_score)
            ORDER BY e.vector <=> :query_embedding
            LIMIT :limit
        """)

        result = await self.db.execute(sql, params)

        return [
            SearchResult(
                concept_id=row.concept_id,
                slug=row.slug,
                concept_kind=row.concept_kind,
                category=row.category,
                scope=row.scope,
                status=row.status,
                matched_term=None,
                term_lang=None,
                term_kind=None,
                score=float(row.score),
                search_type="semantic",
                version_id=row.version_id,
            )
            for row in result.all()
        ]

    def _fuse_results(
        self,
        keyword_results: list[SearchResult],
        semantic_results: list[SearchResult],
    ) -> list[SearchResult]:
        """Fuse keyword and semantic results using RRF or weighted scoring."""
        if self.fusion_method == "rrf":
            return self._rrf_fusion(keyword_results, semantic_results)
        else:
            return self._weighted_fusion(keyword_results, semantic_results)

    def _rrf_fusion(
        self,
        keyword_results: list[SearchResult],
        semantic_results: list[SearchResult],
    ) -> list[SearchResult]:
        """Reciprocal Rank Fusion (RRF)."""
        kw_ranks = {r.concept_id: i + 1 for i, r in enumerate(keyword_results)}
        sem_ranks = {r.concept_id: i + 1 for i, r in enumerate(semantic_results)}

        all_ids = set(kw_ranks.keys()) | set(sem_ranks.keys())

        fused = []
        for cid in all_ids:
            kw_rank = kw_ranks.get(cid)
            sem_rank = sem_ranks.get(cid)

            rrf_score = 0.0
            search_type = ""
            base_result: SearchResult | None = None

            if kw_rank and sem_rank:
                rrf_score = (
                    self.keyword_weight / (self.rrf_k + kw_rank)
                    + self.semantic_weight / (self.rrf_k + sem_rank)
                )
                search_type = "hybrid"
                base_result = keyword_results[kw_rank - 1]
            elif kw_rank:
                rrf_score = self.keyword_weight / (self.rrf_k + kw_rank)
                search_type = "keyword"
                base_result = keyword_results[kw_rank - 1]
            else:
                rrf_score = self.semantic_weight / (self.rrf_k + sem_rank)
                search_type = "semantic"
                base_result = semantic_results[sem_rank - 1]

            if base_result is None:
                continue

            fused.append(
                SearchResult(
                    concept_id=base_result.concept_id,
                    slug=base_result.slug,
                    concept_kind=base_result.concept_kind,
                    category=base_result.category,
                    scope=base_result.scope,
                    status=base_result.status,
                    matched_term=base_result.matched_term,
                    term_lang=base_result.term_lang,
                    term_kind=base_result.term_kind,
                    score=rrf_score,
                    search_type=search_type,
                    version_id=base_result.version_id,
                )
            )

        fused.sort(key=lambda x: x.score, reverse=True)
        return fused

    def _weighted_fusion(
        self,
        keyword_results: list[SearchResult],
        semantic_results: list[SearchResult],
    ) -> list[SearchResult]:
        """Simple weighted score fusion."""
        kw_scores = [r.score for r in keyword_results]
        sem_scores = [r.score for r in semantic_results]

        kw_max = max(kw_scores) if kw_scores else 1.0
        sem_max = max(sem_scores) if sem_scores else 1.0

        kw_map = {r.concept_id: r for r in keyword_results}
        sem_map = {r.concept_id: r for r in semantic_results}

        all_ids = set(kw_map.keys()) | set(sem_map.keys())

        fused = []
        for cid in all_ids:
            kw_result = kw_map.get(cid)
            sem_result = sem_map.get(cid)

            kw_norm = (kw_result.score / kw_max) if kw_result else 0.0
            sem_norm = (sem_result.score / sem_max) if sem_result else 0.0

            fused_score = (
                self.keyword_weight * kw_norm
                + self.semantic_weight * sem_norm
            )

            if kw_result and sem_result:
                search_type = "hybrid"
                base = kw_result
            elif kw_result:
                search_type = "keyword"
                base = kw_result
            else:
                search_type = "semantic"
                base = sem_result

            fused.append(
                SearchResult(
                    concept_id=base.concept_id,
                    slug=base.slug,
                    concept_kind=base.concept_kind,
                    category=base.category,
                    scope=base.scope,
                    status=base.status,
                    matched_term=base.matched_term,
                    term_lang=base.term_lang,
                    term_kind=base.term_kind,
                    score=fused_score,
                    search_type=search_type,
                    version_id=base.version_id,
                )
            )

        fused.sort(key=lambda x: x.score, reverse=True)
        return fused

    async def _enrich_with_citations(self, results: list[SearchResult]) -> None:
        """Fetch citations for result versions."""
        version_ids = [r.version_id for r in results if r.version_id]
        if not version_ids:
            return

        stmt = select(ConceptReference).where(
            ConceptReference.concept_version_id.in_(version_ids)
        )
        result = await self.db.execute(stmt)
        citations = result.scalars().all()

        cit_by_version: dict[str, list[dict]] = {}
        for c in citations:
            cid = c.concept_version_id
            if cid not in cit_by_version:
                cit_by_version[cid] = []
            cit_by_version[cid].append({
                "reference_id": str(c.id),
                "source_id": str(c.source_id),
                "source_key": getattr(c, 'source_key', ''),
                "section": getattr(c, 'section', None),
                "pages": getattr(c, 'pages', None),
                "url": getattr(c, 'url', None),
                "confidence": getattr(c, 'confidence', None),
                "notes": getattr(c, 'notes', None),
            })

        for r in results:
            if r.version_id and str(r.version_id) in cit_by_version:
                r.citations = cit_by_version[str(r.version_id)]

    async def _get_query_embedding(self, query: str, model: str | None) -> list[float] | None:
        """Generate embedding for query text using configured embedding provider."""
        import os
        import traceback
        try:
            from regis.services.embedding_pipeline import EmbeddingGenerator, EmbeddingConfig
            
            # Determine provider and model from environment or parameters
            provider_type = os.getenv("EMBEDDING_PROVIDER", "openai").lower()
            model_name = model or os.getenv("LOCAL_EMBEDDING_MODEL", "all-MiniLM-L6-v2") if provider_type == "local" else os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-large")
            
            # Debug: write to file
            with open("/tmp/search_debug.log", "a") as f:
                f.write(f"_get_query_embedding: provider={provider_type}, model={model_name}, model_param={model}\n")
            
            config = EmbeddingConfig(model=model_name)
            generator = EmbeddingGenerator(config)
            await generator.initialize()
            
            embedding = await generator.generate(query)
            
            # Debug: write to file
            with open("/tmp/search_debug.log", "a") as f:
                f.write(f"_get_query_embedding: generated dim={len(embedding)}\n")
            
            return embedding
        except Exception as e:
            # Debug: write to file
            with open("/tmp/search_debug.log", "a") as f:
                f.write(f"_get_query_embedding: ERROR: {e}\n")
                f.write(f"_get_query_embedding: TRACEBACK:\n{traceback.format_exc()}\n")
            logger.warning(f"Query embedding generation failed: {e}; semantic search disabled", exc_info=True)
            return None


class CitationValidator:
    """Validate citations for concept versions."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def validate_version(self, version_id: UUID) -> SchemaCitationValidationResult:
        """Validate all citations for a concept version."""
        stmt = (
            select(ConceptVersion)
            .options(selectinload(ConceptVersion.references).selectinload(ConceptReference.source))
            .where(ConceptVersion.id == version_id)
        )
        result = await self.db.execute(stmt)
        version = result.scalar_one_or_none()

        if not version:
            raise ValueError(f"Version {version_id} not found")

        total = len(version.references)
        valid = 0
        invalid = 0
        missing_sources: list[str] = []
        broken_links: list[str] = []
        issues: list[str] = []

        for ref in version.references:
            if not ref.source:
                invalid += 1
                missing_sources.append(getattr(ref, 'source_key', 'unknown'))
                issues.append(f"Reference {ref.id}: source not found")
                continue

            if ref.source.kind == "web" and ref.source.url:
                is_valid = await self._validate_url(ref.source.url)
                if not is_valid:
                    invalid += 1
                    broken_links.append(ref.source.url)
                    issues.append(f"Reference {ref.id}: source URL '{ref.source.url}' inaccessible")
                    continue

            valid += 1

        return SchemaCitationValidationResult(
            version_id=version_id,
            total_citations=total,
            valid_citations=valid,
            invalid_citations=invalid,
            missing_sources=missing_sources,
            broken_links=broken_links,
            issues=issues,
        )

    async def validate_org_concepts(
        self,
        org_id: UUID,
        status: str = "published",
    ) -> list[SchemaCitationValidationResult]:
        """Validate citations for all concepts in org."""
        stmt = (
            select(ConceptVersion)
            .join(KnowledgeConcept, ConceptVersion.concept_id == KnowledgeConcept.id)
            .where(
                KnowledgeConcept.org_id == org_id,
                KnowledgeConcept.status == status,
                ConceptVersion.status == "approved",
            )
        )
        result = await self.db.execute(stmt)
        versions = result.scalars().all()

        results = []
        for version in versions:
            results.append(await self.validate_version(version.id))

        return results

    async def _validate_url(self, url: str) -> bool:
        """Check if URL is accessible (HEAD request). Placeholder."""
        return True


async def get_query_embedding(text: str, model: str = "text-embedding-3-large") -> list[float] | None:
    """Generate embedding for query text. To be implemented with provider integration."""
    return None