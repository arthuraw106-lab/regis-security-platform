"""Duplicate detection service for knowledge concepts.

Provides basic duplicate detection using:
- Exact canonical key matching
- Fuzzy text similarity (trigram + token-set)
- Cross-language duplicate detection (EN/FA)
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from regis.db.models import (
    ConceptTerm,
    KnowledgeConcept,
    KnowledgeFlag,
    KnowledgeFlagKind,
    KnowledgeFlagState,
    KnowledgeScope,
)
from regis.services.persian_normalize import (
    normalize_for_search,
    tokenize_and_normalize,
    is_potential_duplicate,
)

logger = logging.getLogger(__name__)


@dataclass
class DuplicateCandidate:
    """A potential duplicate concept."""
    concept_id: str
    slug: str
    concept_kind: str
    category: str | None
    status: str
    matched_term: str
    term_lang: str
    similarity: float
    match_type: str  # "exact", "fuzzy", "cross_lang"


@dataclass
class DuplicateDetectionResult:
    """Result of duplicate detection check."""
    has_duplicates: bool
    candidates: list[DuplicateCandidate]
    best_match: DuplicateCandidate | None


class DuplicateDetector:
    """Detect potential duplicate concepts in the knowledge base."""

    def __init__(
        self,
        db: AsyncSession,
        fuzzy_threshold: float = 0.85,
        cross_lang_threshold: float = 0.80,
    ):
        self.db = db
        self.fuzzy_threshold = fuzzy_threshold
        self.cross_lang_threshold = cross_lang_threshold

    def _should_skip_fuzzy(self) -> bool:
        """Check if fuzzy matching should be skipped (e.g., for SQLite)."""
        return self.fuzzy_threshold >= 1.0

    def _should_skip_cross_lang(self) -> bool:
        """Check if cross-language matching should be skipped (e.g., for SQLite)."""
        return self.cross_lang_threshold >= 1.0

    async def check_duplicate(
        self,
        org_id: str,
        *,
        slug: str | None = None,
        terms: list[tuple[str, str]] | None = None,  # (text, lang)
        concept_kind: str | None = None,
        category: str | None = None,
        exclude_concept_id: str | None = None,
    ) -> DuplicateDetectionResult:
        """
        Check for potential duplicates of a new/updated concept.

        Args:
            org_id: Organization ID
            slug: Proposed slug (exact match check)
            terms: List of (term_text, lang) pairs to check
            concept_kind: Filter by concept kind
            category: Filter by category
            exclude_concept_id: Exclude this concept (for updates)

        Returns:
            DuplicateDetectionResult with candidates
        """
        candidates: list[DuplicateCandidate] = []

        # 1. Exact slug match
        if slug:
            exact = await self._check_exact_slug(org_id, slug, exclude_concept_id)
            if exact:
                candidates.append(exact)

        # 2. Exact term match (preferred terms)
        if terms:
            for term_text, lang in terms:
                exact_term = await self._check_exact_term(
                    org_id, term_text, lang, exclude_concept_id
                )
                if exact_term:
                    candidates.append(exact_term)

        # 3. Fuzzy term match (trigram similarity)
        if terms and not self._should_skip_fuzzy():
            for term_text, lang in terms:
                fuzzy_matches = await self._check_fuzzy_terms(
                    org_id, term_text, lang, concept_kind, category, exclude_concept_id
                )
                candidates.extend(fuzzy_matches)

        # 4. Cross-language duplicate detection
        if terms and not self._should_skip_cross_lang():
            cross_lang_matches = await self._check_cross_language(
                org_id, terms, concept_kind, category, exclude_concept_id
            )
            candidates.extend(cross_lang_matches)

        # Deduplicate by concept_id, keep highest similarity
        unique_candidates: dict[str, DuplicateCandidate] = {}
        for c in candidates:
            if c.concept_id not in unique_candidates or c.similarity > unique_candidates[c.concept_id].similarity:
                unique_candidates[c.concept_id] = c

        sorted_candidates = sorted(
            unique_candidates.values(),
            key=lambda x: x.similarity,
            reverse=True
        )

        best = sorted_candidates[0] if sorted_candidates else None

        return DuplicateDetectionResult(
            has_duplicates=len(sorted_candidates) > 0,
            candidates=sorted_candidates,
            best_match=best,
        )

    async def _check_exact_slug(
        self,
        org_id: str,
        slug: str,
        exclude_concept_id: str | None,
    ) -> DuplicateCandidate | None:
        """Check for exact slug match."""
        stmt = select(KnowledgeConcept).where(
            KnowledgeConcept.org_id == org_id,
            KnowledgeConcept.slug == slug,
        )
        if exclude_concept_id:
            stmt = stmt.where(KnowledgeConcept.id != exclude_concept_id)

        result = await self.db.execute(stmt)
        concept = result.scalar_one_or_none()

        if concept:
            return DuplicateCandidate(
                concept_id=concept.id,
                slug=concept.slug,
                concept_kind=concept.concept_kind,
                category=concept.category,
                status=concept.status,
                matched_term=slug,
                term_lang="slug",
                similarity=1.0,
                match_type="exact",
            )
        return None

    async def _check_exact_term(
        self,
        org_id: str,
        term_text: str,
        lang: str,
        exclude_concept_id: str | None,
    ) -> DuplicateCandidate | None:
        """Check for exact normalized term match."""
        normalized = normalize_for_search(term_text)

        stmt = (
            select(KnowledgeConcept, ConceptTerm)
            .join(ConceptTerm, ConceptTerm.concept_id == KnowledgeConcept.id)
            .where(
                KnowledgeConcept.org_id == org_id,
                ConceptTerm.lang == lang,
                ConceptTerm.text_normalized == normalized,
            )
        )
        if exclude_concept_id:
            stmt = stmt.where(KnowledgeConcept.id != exclude_concept_id)

        result = await self.db.execute(stmt)
        row = result.first()

        if row:
            concept, term = row
            return DuplicateCandidate(
                concept_id=concept.id,
                slug=concept.slug,
                concept_kind=concept.concept_kind,
                category=concept.category,
                status=concept.status,
                matched_term=term.text,
                term_lang=lang,
                similarity=1.0,
                match_type="exact",
            )
        return None

    async def _check_fuzzy_terms(
        self,
        org_id: str,
        term_text: str,
        lang: str,
        concept_kind: str | None,
        category: str | None,
        exclude_concept_id: str | None,
    ) -> list[DuplicateCandidate]:
        """Check for fuzzy term matches using trigram similarity."""
        normalized = normalize_for_search(term_text)

        # Use pg_trgm similarity
        conditions = [
            "kc.org_id = :org_id",
            "ct.lang = :lang",
            "similarity(ct.text_normalized, :query) >= :threshold",
        ]
        params = {
            "org_id": str(org_id),
            "lang": lang,
            "query": normalized,
            "threshold": self.fuzzy_threshold,
        }

        if concept_kind:
            conditions.append("kc.concept_kind = :concept_kind")
            params["concept_kind"] = concept_kind
        if category:
            conditions.append("kc.category = :category")
            params["category"] = category
        if exclude_concept_id:
            conditions.append("kc.id != :exclude_id")
            params["exclude_id"] = str(exclude_concept_id)

        where_clause = " AND ".join(conditions)

        sql = f"""
            SELECT
                kc.id as concept_id,
                kc.slug,
                kc.concept_kind,
                kc.category,
                kc.status,
                ct.text as matched_term,
                ct.lang as term_lang,
                similarity(ct.text_normalized, :query) as sim
            FROM knowledge_concepts kc
            JOIN concept_terms ct ON ct.concept_id = kc.id
            WHERE {where_clause}
            ORDER BY sim DESC
            LIMIT 10
        """

        from sqlalchemy import text
        result = await self.db.execute(text(sql), params)

        candidates = []
        for row in result.all():
            candidates.append(DuplicateCandidate(
                concept_id=row.concept_id,
                slug=row.slug,
                concept_kind=row.concept_kind,
                category=row.category,
                status=row.status,
                matched_term=row.matched_term,
                term_lang=row.term_lang,
                similarity=float(row.sim),
                match_type="fuzzy",
            ))

        return candidates

    async def _check_cross_language(
        self,
        org_id: str,
        terms: list[tuple[str, str]],
        concept_kind: str | None,
        category: str | None,
        exclude_concept_id: str | None,
    ) -> list[DuplicateCandidate]:
        """Check for cross-language duplicates (e.g., EN term matches FA term)."""
        candidates = []

        # Group terms by language
        terms_by_lang: dict[str, list[str]] = {}
        for text, lang in terms:
            if lang not in terms_by_lang:
                terms_by_lang[lang] = []
            terms_by_lang[lang].append(text)

        # If we have both EN and FA, check cross-language
        if "en" in terms_by_lang and "fa" in terms_by_lang:
            for en_term in terms_by_lang["en"]:
                for fa_term in terms_by_lang["fa"]:
                    is_dup, score = is_potential_duplicate(
                        en_term, fa_term, threshold=self.cross_lang_threshold, stem=True
                    )
                    if is_dup:
                        # Search for concepts matching either term
                        fuzzy_en = await self._check_fuzzy_terms(
                            org_id, en_term, "en", concept_kind, category, exclude_concept_id
                        )
                        fuzzy_fa = await self._check_fuzzy_terms(
                            org_id, fa_term, "fa", concept_kind, category, exclude_concept_id
                        )
                        # Boost similarity for cross-lang matches
                        for c in fuzzy_en + fuzzy_fa:
                            c.similarity = max(c.similarity, score)
                            c.match_type = "cross_lang"
                        candidates.extend(fuzzy_en)
                        candidates.extend(fuzzy_fa)

        return candidates

    async def flag_duplicates(
        self,
        org_id: str,
        concept_id: str,
        detected_by: str = "auto",
    ) -> list[KnowledgeFlag]:
        """
        Run duplicate detection and create flags for found duplicates.

        Returns list of created flags.
        """
        # Get the concept's terms
        stmt = select(ConceptTerm).where(ConceptTerm.concept_id == concept_id)
        result = await self.db.execute(stmt)
        terms = [(t.text, t.lang.value) for t in result.scalars().all()]

        if not terms:
            return []

        # Get concept details
        stmt = select(KnowledgeConcept).where(KnowledgeConcept.id == concept_id)
        result = await self.db.execute(stmt)
        concept = result.scalar_one_or_none()
        if not concept:
            return []

        # Check for duplicates
        result = await self.check_duplicate(
            org_id=org_id,
            slug=concept.slug,
            terms=terms,
            concept_kind=concept.concept_kind,
            category=concept.category,
            exclude_concept_id=concept_id,
        )

        flags = []
        for candidate in result.candidates:
            # Check if flag already exists
            stmt = select(KnowledgeFlag).where(
                KnowledgeFlag.concept_id == concept_id,
                KnowledgeFlag.kind == KnowledgeFlagKind.POSSIBLE_DUPLICATE,
                KnowledgeFlag.details["other_concept_id"].astext == str(candidate.concept_id),
                KnowledgeFlag.state == KnowledgeFlagState.OPEN,
            )
            result = await self.db.execute(stmt)
            if result.scalar_one_or_none():
                continue

            flag = KnowledgeFlag(
                concept_id=concept_id,
                kind=KnowledgeFlagKind.POSSIBLE_DUPLICATE,
                details={
                    "other_concept_id": str(candidate.concept_id),
                    "other_slug": candidate.slug,
                    "matched_term": candidate.matched_term,
                    "term_lang": candidate.term_lang,
                    "similarity": candidate.similarity,
                    "match_type": candidate.match_type,
                },
                state=KnowledgeFlagState.OPEN,
                detected_by=detected_by,
            )
            self.db.add(flag)
            flags.append(flag)

        if flags:
            await self.db.flush()

        return flags


async def run_duplicate_detection(
    db: AsyncSession,
    org_id: str,
    limit: int = 100,
) -> dict[str, Any]:
    """
    Batch duplicate detection for all concepts in an org.

    Returns summary of flags created.
    """
    stmt = (
        select(KnowledgeConcept)
        .where(
            KnowledgeConcept.org_id == org_id,
            KnowledgeConcept.status.in_(["published", "in_review"]),
        )
        .limit(limit)
    )
    result = await db.execute(stmt)
    concepts = result.scalars().all()

    total_checked = 0
    total_flags = 0

    for concept in concepts:
        detector = DuplicateDetector(db)
        flags = await detector.flag_duplicates(org_id, concept.id)
        total_checked += 1
        total_flags += len(flags)

    await db.commit()

    return {
        "concepts_checked": total_checked,
        "flags_created": total_flags,
    }


__all__ = [
    "DuplicateCandidate",
    "DuplicateDetectionResult",
    "DuplicateDetector",
    "run_duplicate_detection",
]