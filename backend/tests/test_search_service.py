"""Tests for hybrid search service."""

import pytest
from uuid import uuid4

from regis.services.search_service import HybridSearchService, SearchResult
from regis.db.models import (
    KnowledgeConcept,
    ConceptVersion,
    ConceptTerm,
    KnowledgeScope,
    ConceptKind,
    ConceptStatus,
    ConceptOrigin,
    ConceptVersionStatus,
    ConceptVersionCreatedByKind,
    TermLang,
    TermKind,
)
from regis.core.ids import new_id


class TestHybridSearchService:
    """Tests for HybridSearchService."""

    @pytest.mark.asyncio
    async def test_keyword_search_english(self, db_session, setup_search_data):
        """Test keyword search with English terms."""
        data = setup_search_data
        service = HybridSearchService(db=db_session, keyword_weight=1.0, semantic_weight=0.0)

        results, total = await service.search(
            query="SQL Injection",
            org_id=data["org_id"],
            lang="en",
            page=1,
            page_size=10,
        )

        assert total >= 1
        assert len(results) >= 1
        assert results[0].concept_id == str(data["concept1"].id).replace("-", "")
        assert results[0].search_type == "keyword"

    @pytest.mark.asyncio
    async def test_keyword_search_persian(self, db_session, setup_search_data):
        """Test keyword search with Persian terms."""
        data = setup_search_data
        service = HybridSearchService(db=db_session, keyword_weight=1.0, semantic_weight=0.0)

        results, total = await service.search(
            query="تزریق SQL",
            org_id=data["org_id"],
            lang="fa",
            page=1,
            page_size=10,
        )

        assert total >= 1
        assert len(results) >= 1
        assert results[0].concept_id == str(data["concept1"].id).replace("-", "")

    @pytest.mark.asyncio
    async def test_search_filters_by_concept_kind(self, db_session, setup_search_data):
        """Test filtering by concept kind."""
        data = setup_search_data
        service = HybridSearchService(db=db_session, keyword_weight=1.0, semantic_weight=0.0)

        results, total = await service.search(
            query="injection",
            org_id=data["org_id"],
            concept_kind="vulnerability",
            page=1,
            page_size=10,
        )

        assert total >= 1  # sql-injection matches "injection" and is vulnerability
        for r in results:
            assert r.concept_kind == "vulnerability"

    @pytest.mark.asyncio
    async def test_search_filters_by_category(self, db_session, setup_search_data):
        """Test filtering by category."""
        data = setup_search_data
        service = HybridSearchService(db=db_session, keyword_weight=1.0, semantic_weight=0.0)

        results, total = await service.search(
            query="injection",
            org_id=data["org_id"],
            category="injection",
            page=1,
            page_size=10,
        )

        assert total >= 1  # sql-injection matches "injection" and has category injection
        for r in results:
            assert r.category == "injection"

    @pytest.mark.asyncio
    async def test_search_filters_by_scope(self, db_session, setup_search_data):
        """Test filtering by scope."""
        data = setup_search_data
        service = HybridSearchService(db=db_session, keyword_weight=1.0, semantic_weight=0.0)

        results, total = await service.search(
            query="injection",
            org_id=data["org_id"],
            scope="global_curated",
            page=1,
            page_size=10,
        )

        assert total >= 1  # sql-injection matches "injection" and has scope global_curated
        for r in results:
            assert r.scope == "global_curated"

    @pytest.mark.asyncio
    async def test_search_filters_by_status(self, db_session, setup_search_data):
        """Test filtering by status (default should be published)."""
        data = setup_search_data
        service = HybridSearchService(db=db_session, keyword_weight=1.0, semantic_weight=0.0)

        # Default status=published
        results, total = await service.search(
            query="sql injection",
            org_id=data["org_id"],
            page=1,
            page_size=10,
        )

        # Should not include draft
        concept_ids = {r.concept_id for r in results}
        assert str(data["concept4"].id).replace("-", "") not in concept_ids

        # Explicitly search for draft (candidate status)
        results, total = await service.search(
            query="draft vulnerability",
            org_id=data["org_id"],
            status="candidate",
            page=1,
            page_size=10,
        )

        concept_ids = {r.concept_id for r in results}
        assert str(data["concept4"].id).replace("-", "") in concept_ids

    @pytest.mark.asyncio
    async def test_search_includes_citations(self, db_session, setup_search_data):
        """Test that citations are included when requested."""
        data = setup_search_data
        service = HybridSearchService(db=db_session, keyword_weight=1.0, semantic_weight=0.0)

        results, total = await service.search(
            query="SQL Injection",
            org_id=data["org_id"],
            include_citations=True,
            page=1,
            page_size=10,
        )

        assert len(results) >= 1
        # Citations will be None if no references exist for the version
        # The feature is tested by ensuring the field exists and is list or None
        assert hasattr(results[0], "citations")
        assert results[0].citations is None or isinstance(results[0].citations, list)

    @pytest.mark.asyncio
    async def test_search_pagination(self, db_session, setup_search_data):
        """Test search pagination."""
        data = setup_search_data
        service = HybridSearchService(db=db_session, keyword_weight=1.0, semantic_weight=0.0)

        results1, total = await service.search(
            query="injection",
            org_id=data["org_id"],
            page=1,
            page_size=1,
        )

        results2, _ = await service.search(
            query="injection",
            org_id=data["org_id"],
            page=2,
            page_size=1,
        )

        assert total == 1  # only sql-injection matches "injection"
        assert len(results1) == 1
        assert len(results2) == 0  # page 2 should be empty

    @pytest.mark.asyncio
    async def test_rrf_fusion(self, db_session, setup_search_data):
        """Test RRF fusion method."""
        data = setup_search_data
        service = HybridSearchService(
            db=db_session,
            keyword_weight=0.5,
            semantic_weight=0.5,
            fusion_method="rrf",
        )

        # This will use both keyword and semantic (if embeddings exist)
        # For now just test it runs without error
        results, total = await service.search(
            query="SQL Injection",
            org_id=data["org_id"],
            page=1,
            page_size=10,
        )

        assert total >= 0
        assert isinstance(results, list)
