"""Search API endpoints: hybrid keyword + semantic search with citation validation."""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from regis.api.deps import get_current_user, get_db
from regis.api.schemas import (
    CitationValidationResult,
    ConceptKind,
    ConceptStatus,
    ConceptTermKind,
    ConceptTermLang,
    DictionarySuggestionItem,
    DictionarySuggestionRequest,
    DictionarySuggestionResponse,
    KnowledgeScope,
    SearchRequest,
    SearchResponse,
    SearchResultItem,
)
from regis.core.ids import new_id
from regis.core.pagination import paginate
from regis.core.rbac import Permissions
from regis.db.models import (
    ConceptReference,
    ConceptTerm,
    ConceptVersion,
    Embedding,
    KnowledgeConcept,
    KnowledgeSource,
    Membership,
    Organization,
    ReviewTask,
)
from regis.services.search_service import CitationValidator, HybridSearchService

router = APIRouter(prefix="/search", tags=["search"])


async def verify_org_access(
    org_id: UUID,
    current_user: Annotated[Any, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Organization:
    """Verify user has access to organization."""
    result = await db.execute(select(Organization).where(Organization.id == org_id))
    org = result.scalar_one_or_none()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")

    membership_result = await db.execute(
        select(Membership).where(
            Membership.org_id == org_id,
            Membership.user_id == str(current_user.id),
        )
    )
    membership = membership_result.scalar_one_or_none()

    if not membership:
        from regis.core.rbac import get_user_permissions
        permissions = await get_user_permissions(db, str(current_user.id))
        if Permissions.ADMIN_ALL not in permissions:
            raise HTTPException(status_code=403, detail="Access denied to organization")

    return org


CurrentUser = Annotated[Any, Depends(get_current_user)]
DBSession = Annotated[AsyncSession, Depends(get_db)]


@router.post("", response_model=SearchResponse)
async def hybrid_search(
    request: SearchRequest,
    db: DBSession,
    current_user: CurrentUser,
) -> SearchResponse:
    """
    Hybrid search: keyword (trigram/FTS) + semantic (pgvector) with reciprocal rank fusion.

    - **q**: Search query text
    - **org_id**: Organization to search within
    - **project_id**: Optional project filter
    - **kinds**: Filter by concept kinds
    - **categories**: Filter by categories
    - **scope**: Filter by scope (global/org/project)
    - **include_semantic**: Enable semantic search component
    - **include_keyword**: Enable keyword search component
    - **limit**: Results per page (max 100)
    - **offset**: Pagination offset
    - **min_score**: Minimum combined score threshold
    """
    if not request.org_id:
        raise HTTPException(status_code=400, detail="org_id is required")

    await verify_org_access(request.org_id, current_user, db)

    service = HybridSearchService(
        db,
        keyword_weight=0.4 if request.include_keyword else 0.0,
        semantic_weight=0.6 if request.include_semantic else 0.0,
        fusion_method="rrf",
    )

    # Build embedding model if semantic enabled
    import os
    if request.include_semantic:
        provider_type = os.getenv("EMBEDDING_PROVIDER", "openai").lower()
        if provider_type == "local":
            embedding_model = os.getenv("LOCAL_EMBEDDING_MODEL", "all-MiniLM-L6-v2")
        else:
            embedding_model = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-large")
    else:
        embedding_model = None
    
    # Debug: write to file
    with open("/tmp/search_debug.log", "a") as f:
        f.write(f"Search API: include_semantic={request.include_semantic}, embedding_model={embedding_model}, provider={os.getenv('EMBEDDING_PROVIDER')}\n")

    results, total = await service.search(
        query=request.q,
        org_id=request.org_id,
        lang="en",
        concept_kind=request.kinds[0].value if request.kinds else None,
        category=request.categories[0] if request.categories else None,
        scope=request.scope.value if request.scope else None,
        status="published",
        page=1,
        page_size=request.limit,
        include_citations=True,
        embedding_model=embedding_model,
    )

    # Convert to response schema
    items = [
        SearchResultItem(
            concept_id=r.concept_id,
            concept_slug=r.slug,
            concept_kind=ConceptKind(r.concept_kind) if r.concept_kind else ConceptKind.TERM,
            category=r.category,
            scope=KnowledgeScope(r.scope) if r.scope else KnowledgeScope.ORG_PRIVATE,
            status=ConceptStatus(r.status) if r.status else ConceptStatus.PUBLISHED,
            matched_terms=[r.matched_term] if r.matched_term else [],
            best_match_text=r.matched_term or r.slug,
            best_match_lang=r.term_lang or "en",
            keyword_score=r.score if r.search_type in ("keyword", "hybrid") else None,
            semantic_score=r.score if r.search_type in ("semantic", "hybrid") else None,
            combined_score=r.score,
            current_version=None,
            snippet=None,
        )
        for r in results
    ]

    return SearchResponse(
        items=items,
        total=total,
        took_ms=0,
        query=request.q,
    )


@router.get("/suggestions", response_model=DictionarySuggestionResponse)
async def search_suggestions(
    request: Annotated[DictionarySuggestionRequest, Depends()],
    db: DBSession,
    current_user: CurrentUser,
) -> DictionarySuggestionResponse:
    """
    Prefix autocomplete for dictionary terms.

    - **prefix**: Text prefix to complete
    - **lang**: Language filter (default: en)
    - **limit**: Max suggestions (default: 10, max: 50)
    - **kinds**: Concept kind filter
    - **categories**: Concept category filter
    """
    await verify_org_access(request.org_id, current_user, db)

    conditions = [
        "kc.org_id = :org_id",
        "kc.status IN ('published', 'in_review', 'candidate')",
        "ct.lang = :lang",
        "ct.text_normalized ILIKE :prefix",
    ]
    params = {
        "org_id": str(request.org_id),
        "lang": request.lang.value,
        "prefix": f"{request.prefix}%",
    }

    if request.kinds:
        conditions.append("kc.concept_kind = ANY(:kinds)")
        params["kinds"] = [k.value for k in request.kinds]
    if request.categories:
        conditions.append("kc.category = ANY(:categories)")
        params["categories"] = request.categories

    where_clause = " AND ".join(conditions)

    sql = f"""
        SELECT DISTINCT ON (ct.text)
            ct.text,
            ct.lang,
            ct.kind,
            kc.id as concept_id,
            kc.slug,
            kc.concept_kind,
            kc.category
        FROM knowledge_concepts kc
        JOIN concept_terms ct ON ct.concept_id = kc.id
        WHERE {where_clause}
        ORDER BY ct.text
        LIMIT :limit
    """

    params["limit"] = request.limit

    result = await db.execute(text(sql), params)

    suggestions = [
        DictionarySuggestionItem(
            concept_id=row.concept_id,
            concept_slug=row.slug,
            concept_kind=ConceptKind(row.concept_kind),
            term_text=row.text,
            term_lang=ConceptTermLang(row.lang),
            term_kind=ConceptTermKind(row.kind),
            category=row.category,
            scope=KnowledgeScope.ORG_PRIVATE,  # default, will be overridden if needed
        )
        for row in result.all()
    ]

    return DictionarySuggestionResponse(items=suggestions)


# --- Citation Validation ---

@router.post(
    "/citations/validate/{version_id}",
    response_model=CitationValidationResult,
    status_code=status.HTTP_200_OK,
)
async def validate_citations(
    version_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    org_id: UUID = Query(..., description="Organization ID"),
) -> CitationValidationResult:
    """Validate all citations for a concept version."""
    await verify_org_access(org_id, current_user, db)

    # Verify version belongs to org
    stmt = (
        select(ConceptVersion)
        .join(KnowledgeConcept)
        .where(ConceptVersion.id == version_id, KnowledgeConcept.org_id == org_id)
    )
    result = await db.execute(stmt)
    version = result.scalar_one_or_none()
    if not version:
        raise HTTPException(status_code=404, detail="Version not found in organization")

    validator = CitationValidator(db)
    return await validator.validate_version(version_id)


@router.post(
    "/citations/validate-org",
    response_model=list[CitationValidationResult],
)
async def validate_org_citations(
    db: DBSession,
    current_user: CurrentUser,
    org_id: UUID = Query(..., description="Organization ID"),
    status: str = Query("published"),
) -> list[CitationValidationResult]:
    """Validate citations for all published concepts in an organization."""
    await verify_org_access(org_id, current_user, db)

    validator = CitationValidator(db)
    return await validator.validate_org_concepts(org_id, status=status)


# --- Knowledge Source endpoints ---

@router.get("/sources")
async def list_sources(
    db: DBSession,
    current_user: CurrentUser,
    org_id: UUID = Query(..., description="Organization ID"),
    kind: str | None = Query(None),
    status: str | None = Query(None),
) -> list[dict[str, Any]]:
    """List knowledge sources for citation linking."""
    await verify_org_access(org_id, current_user, db)

    from regis.db.models import KnowledgeSourceStatus

    stmt = select(KnowledgeSource).where(KnowledgeSource.org_id == org_id)
    if kind:
        stmt = stmt.where(KnowledgeSource.kind == kind)
    if status:
        stmt = stmt.where(KnowledgeSource.status == KnowledgeSourceStatus(status))
    stmt = stmt.order_by(KnowledgeSource.kind, KnowledgeSource.title)

    result = await db.execute(stmt)
    sources = result.scalars().all()

    return [
        {
            "id": str(s.id),
            "kind": s.kind.value,
            "title": s.title,
            "publisher": s.publisher,
            "url": s.url,
            "identifier": s.identifier,
            "license": s.license,
            "redistribution_allowed": s.redistribution_allowed,
            "reliability": s.reliability.value,
            "status": s.status.value,
        }
        for s in sources
    ]


@router.post("/sources", status_code=status.HTTP_201_CREATED)
async def create_source(
    db: DBSession,
    current_user: CurrentUser,
    org_id: UUID = Query(..., description="Organization ID"),
    kind: str = Query(..., pattern="^(cve|cwe|capec|attack|standard|regulation|framework|custom)$"),
    title: str = Query(..., min_length=1, max_length=500),
    publisher: str | None = Query(None, max_length=300),
    url: str | None = Query(None, max_length=1000),
    identifier: str | None = Query(None, max_length=100),
    license: str | None = Query(None, max_length=100),
    redistribution_allowed: bool = Query(False),
    reliability: str = Query("unverified"),
) -> dict[str, Any]:
    """Create a knowledge source."""
    await verify_org_access(org_id, current_user, db)

    from regis.db.models import KnowledgeSourceKind, KnowledgeSourceReliability, KnowledgeSourceStatus

    source = KnowledgeSource(
        id=new_id(),
        org_id=org_id,
        kind=KnowledgeSourceKind(kind),
        title=title,
        publisher=publisher,
        url=url,
        identifier=identifier,
        license=license,
        redistribution_allowed=redistribution_allowed,
        reliability=KnowledgeSourceReliability(reliability),
        status=KnowledgeSourceStatus.ACTIVE,
    )
    db.add(source)
    await db.commit()
    await db.refresh(source)

    return {
        "id": str(source.id),
        "kind": source.kind.value,
        "title": source.title,
        "publisher": source.publisher,
        "url": source.url,
        "identifier": source.identifier,
        "license": source.license,
        "redistribution_allowed": source.redistribution_allowed,
        "reliability": source.reliability.value,
        "status": source.status.value,
    }