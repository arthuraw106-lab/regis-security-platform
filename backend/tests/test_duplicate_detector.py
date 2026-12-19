"""Tests for duplicate detection service."""

import pytest
from sqlalchemy import inspect
from uuid import uuid4

from regis.services.duplicate_detector import (
    DuplicateDetector,
    DuplicateCandidate,
    DuplicateDetectionResult,
)
from regis.db.models import (
    KnowledgeConcept,
    ConceptTerm,
    KnowledgeScope,
    ConceptKind,
    ConceptStatus,
    ConceptOrigin,
    TermLang,
    TermKind,
)
from regis.core.ids import new_id


def is_sqlite(db_session) -> bool:
    """Check if the database dialect is SQLite."""
    return db_session.bind.dialect.name == "sqlite"


class TestDuplicateDetector:
    """Tests for DuplicateDetector class."""

    @pytest.fixture
    async def setup_concepts(self, db_session):
        """Create test concepts for duplicate detection."""
        org_id = new_id()

        # Concept 1: SQL Injection (English)
        concept1 = KnowledgeConcept(
            id=new_id(),
            org_id=org_id,
            slug="sql-injection",
            concept_kind=ConceptKind.VULNERABILITY,
            category="injection",
            scope=KnowledgeScope.GLOBAL_CURATED,
            status=ConceptStatus.PUBLISHED,
            origin=ConceptOrigin.HUMAN,
            canonical_key="sql injection",
        )

        # Concept 2: XSS (English)
        concept2 = KnowledgeConcept(
            id=new_id(),
            org_id=org_id,
            slug="cross-site-scripting",
            concept_kind=ConceptKind.VULNERABILITY,
            category="injection",
            scope=KnowledgeScope.GLOBAL_CURATED,
            status=ConceptStatus.PUBLISHED,
            origin=ConceptOrigin.HUMAN,
            canonical_key="cross site scripting",
        )

        # Concept 3: SQL Injection (Persian)
        concept3 = KnowledgeConcept(
            id=new_id(),
            org_id=org_id,
            slug="sql-injection-fa",
            concept_kind=ConceptKind.VULNERABILITY,
            category="injection",
            scope=KnowledgeScope.GLOBAL_CURATED,
            status=ConceptStatus.PUBLISHED,
            origin=ConceptOrigin.HUMAN,
            canonical_key="تزریق sql",
        )

        db_session.add_all([concept1, concept2, concept3])
        await db_session.flush()

        # Terms for concept1
        term1_en = ConceptTerm(
            concept_id=concept1.id,
            lang=TermLang.EN,
            text="SQL Injection",
            text_normalized="sql injection",
            kind=TermKind.PREFERRED,
        )
        term1_alt = ConceptTerm(
            concept_id=concept1.id,
            lang=TermLang.FA,
            text="اس‌کیو‌ال‌آی",
            text_normalized="اس‌کیو‌ال‌آی",
            kind=TermKind.ABBREVIATION,
        )

        # Terms for concept2
        term2_en = ConceptTerm(
            concept_id=concept2.id,
            lang=TermLang.EN,
            text="Cross-Site Scripting",
            text_normalized="cross site scripting",
            kind=TermKind.PREFERRED,
        )
        term2_alt = ConceptTerm(
            concept_id=concept2.id,
            lang=TermLang.FA,
            text="اکس‌اس‌اس",
            text_normalized="اکس‌اس‌اس",
            kind=TermKind.ABBREVIATION,
        )

        # Terms for concept3 (Persian)
        term3_fa = ConceptTerm(
            concept_id=concept3.id,
            lang=TermLang.FA,
            text="تزریق SQL",
            text_normalized="تزریق sql",
            kind=TermKind.PREFERRED,
        )

        db_session.add_all([term1_en, term1_alt, term2_en, term2_alt, term3_fa])
        await db_session.commit()

        return {
            "org_id": org_id,
            "concept1": concept1,
            "concept2": concept2,
            "concept3": concept3,
        }

    async def test_exact_slug_match(self, db_session, setup_concepts):
        """Test exact slug duplicate detection."""
        detector = DuplicateDetector(db_session)
        data = setup_concepts

        result = await detector.check_duplicate(
            org_id=data["org_id"],
            slug="sql-injection",
        )

        assert result.has_duplicates is True
        assert result.best_match is not None
        assert result.best_match.match_type == "exact"
        assert result.best_match.concept_id == data["concept1"].id

    async def test_exact_term_match(self, db_session, setup_concepts):
        """Test exact term duplicate detection."""
        # Disable fuzzy and cross-language checks to avoid similarity() call in SQLite
        detector = DuplicateDetector(db_session, fuzzy_threshold=1.0, cross_lang_threshold=1.0)
        data = setup_concepts

        result = await detector.check_duplicate(
            org_id=data["org_id"],
            terms=[("SQL Injection", "en")],
        )

        assert result.has_duplicates is True
        assert result.best_match is not None
        assert result.best_match.match_type == "exact"
        assert result.best_match.concept_id == data["concept1"].id
        assert result.best_match.term_lang == "en"

    async def test_fuzzy_term_match(self, db_session, setup_concepts):
        """Test fuzzy term duplicate detection."""
        if is_sqlite(db_session):
            pytest.skip("Requires PostgreSQL pg_trgm extension for similarity()")
        detector = DuplicateDetector(db_session, fuzzy_threshold=0.7)
        data = setup_concepts

        # Similar but not exact term
        result = await detector.check_duplicate(
            org_id=data["org_id"],
            terms=[("SQL Injecton", "en")],  # Typo
        )

        assert result.has_duplicates is True
        assert result.best_match is not None
        assert result.best_match.match_type == "fuzzy"
        assert result.best_match.similarity > 0.7

    async def test_cross_language_detection(self, db_session, setup_concepts):
        """Test cross-language duplicate detection."""
        if is_sqlite(db_session):
            pytest.skip("Requires PostgreSQL pg_trgm extension for similarity()")
        detector = DuplicateDetector(db_session, cross_lang_threshold=0.7)
        data = setup_concepts

        # Both English and Persian terms for same concept
        result = await detector.check_duplicate(
            org_id=data["org_id"],
            terms=[("SQL Injection", "en"), ("تزریق SQL", "fa")],
        )

        assert result.has_duplicates is True
        # Should find both concept1 (EN) and concept3 (FA)
        concept_ids = {c.concept_id for c in result.candidates}
        assert data["concept1"].id in concept_ids
        assert data["concept3"].id in concept_ids

    async def test_no_duplicate_for_unique(self, db_session, setup_concepts):
        """Test no duplicate found for unique concept."""
        if is_sqlite(db_session):
            pytest.skip("Requires PostgreSQL pg_trgm extension for similarity()")
        detector = DuplicateDetector(db_session)
        data = setup_concepts

        result = await detector.check_duplicate(
            org_id=data["org_id"],
            slug="brand-new-vulnerability",
            terms=[("Brand New Vulnerability", "en")],
        )

        assert result.has_duplicates is False
        assert result.best_match is None

    async def test_exclude_concept_id(self, db_session, setup_concepts):
        """Test excluding a concept from duplicate check (for updates)."""
        # Disable fuzzy and cross-language checks to avoid similarity() call in SQLite
        detector = DuplicateDetector(db_session, fuzzy_threshold=1.0, cross_lang_threshold=1.0)
        data = setup_concepts

        result = await detector.check_duplicate(
            org_id=data["org_id"],
            slug="sql-injection",
            exclude_concept_id=data["concept1"].id,
        )

        # Should not find duplicate because we excluded the matching concept
        assert result.has_duplicates is False

    async def test_flag_duplicates(self, db_session, setup_concepts):
        """Test creating duplicate flags."""
        from regis.db.models import KnowledgeFlag, KnowledgeFlagKind, KnowledgeFlagState

        # Disable fuzzy and cross-language checks to avoid similarity() call in SQLite
        detector = DuplicateDetector(db_session, fuzzy_threshold=1.0, cross_lang_threshold=1.0)
        data = setup_concepts

        # Create a new concept that duplicates concept1's terms but with different canonical_key
        new_concept = KnowledgeConcept(
            id=new_id(),
            org_id=data["org_id"],
            slug="sql-injection-v2",
            concept_kind=ConceptKind.VULNERABILITY,
            category="injection",
            scope=KnowledgeScope.GLOBAL_CURATED,
            status=ConceptStatus.PUBLISHED,
            origin=ConceptOrigin.HUMAN,
            canonical_key="sql injection v2",  # Different canonical_key to avoid unique constraint
        )
        db_session.add(new_concept)
        await db_session.flush()

        # Add terms that match concept1's preferred term
        term = ConceptTerm(
            concept_id=new_concept.id,
            lang=TermLang.EN,
            text="SQL Injection",
            text_normalized="sql injection",
            kind=TermKind.PREFERRED,
        )
        db_session.add(term)
        await db_session.commit()

        # Run flag detection
        flags = await detector.flag_duplicates(data["org_id"], new_concept.id)

        assert len(flags) > 0
        assert flags[0].kind == KnowledgeFlagKind.POSSIBLE_DUPLICATE
        assert flags[0].state == KnowledgeFlagState.OPEN
        assert flags[0].details["other_concept_id"] == data["concept1"].id


if __name__ == "__main__":
    pytest.main([__file__, "-v"])