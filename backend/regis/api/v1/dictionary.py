"""Dictionary API endpoints."""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func, or_, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from regis.api.deps import get_current_user, get_db
from regis.api.schemas import (
    ConceptKind,
    ConceptStatus,
    ConceptTermKind,
    ConceptTermLang,
    ConceptVersionCreatedBy,
    ConceptVersionRead,
    ConceptVersionStatus,
    DictionarySuggestionRequest,
    DictionarySuggestionResponse,
    DictionarySuggestionItem,
    KnowledgeConceptCreate,
    KnowledgeConceptDetail,
    KnowledgeConceptRead,
    KnowledgeConceptUpdate,
    KnowledgeScope,
    KnowledgeSourceCreate,
    KnowledgeSourceRead,
    KnowledgeSourceStatus,
    KnowledgeSourceUpdate,
    PaginatedResponse,
    ReviewTaskKind,
    ReviewTaskRead,
    ReviewTaskState,
)
from regis.core.ids import new_id
from regis.core.pagination import paginate
from regis.core.rbac import Permissions, require_permission
from regis.db.models import (
    ConceptTerm,
    KnowledgeConcept,
    KnowledgeSource,
    ReviewTask,
    Membership,
    Organization,
)

router = APIRouter(prefix="/dictionary", tags=["dictionary"])


async def verify_org_access(
    org_id: UUID,
    current_user: Annotated[Any, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Organization:
    """Verify user has access to organization (member or admin)."""
    result = await db.execute(select(Organization).where(Organization.id == org_id))
    org = result.scalar_one_or_none()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")

    # Check membership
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


# --- Knowledge Sources ---

@router.post(
    "/sources",
    response_model=KnowledgeSourceRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_knowledge_source(
    source_data: KnowledgeSourceCreate,
    db: DBSession,
    current_user: CurrentUser,
    org_id: UUID = Query(..., description="Organization ID"),
) -> KnowledgeSourceRead:
    """Create a new knowledge source."""
    await verify_org_access(org_id, current_user, db)

    source = KnowledgeSource(
        id=new_id(),
        org_id=org_id,
        **source_data.model_dump(),
    )
    db.add(source)
    await db.commit()
    await db.refresh(source)
    return KnowledgeSourceRead.model_validate(source)


@router.get("/sources", response_model=PaginatedResponse[KnowledgeSourceRead])
async def list_knowledge_sources(
    db: DBSession,
    current_user: CurrentUser,
    org_id: UUID = Query(..., description="Organization ID"),
    kind: str | None = Query(None),
    source_status: KnowledgeSourceStatus | None = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> PaginatedResponse[KnowledgeSourceRead]:
    """List knowledge sources."""
    await verify_org_access(org_id, current_user, db)

    stmt = select(KnowledgeSource).where(KnowledgeSource.org_id == org_id)
    if kind:
        stmt = stmt.where(KnowledgeSource.kind == kind)
    if source_status:
        stmt = stmt.where(KnowledgeSource.status == source_status)
    stmt = stmt.order_by(KnowledgeSource.retrieved_at.desc())
    return await paginate(db, stmt, page, page_size, KnowledgeSourceRead)


@router.get("/sources/{source_id}", response_model=KnowledgeSourceRead)
async def get_knowledge_source(
    source_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    org_id: UUID = Query(..., description="Organization ID"),
) -> KnowledgeSourceRead:
    """Get a knowledge source by ID."""
    await verify_org_access(org_id, current_user, db)

    source = await db.get(KnowledgeSource, source_id)
    if not source or source.org_id != org_id:
        raise HTTPException(status_code=404, detail="Knowledge source not found")
    return KnowledgeSourceRead.model_validate(source)


@router.patch("/sources/{source_id}", response_model=KnowledgeSourceRead)
async def update_knowledge_source(
    source_id: UUID,
    source_data: KnowledgeSourceUpdate,
    db: DBSession,
    current_user: CurrentUser,
    org_id: UUID = Query(..., description="Organization ID"),
) -> KnowledgeSourceRead:
    """Update a knowledge source."""
    await verify_org_access(org_id, current_user, db)

    source = await db.get(KnowledgeSource, source_id)
    if not source or source.org_id != org_id:
        raise HTTPException(status_code=404, detail="Knowledge source not found")
    for field, value in source_data.model_dump(exclude_unset=True).items():
        setattr(source, field, value)
    await db.commit()
    await db.refresh(source)
    return KnowledgeSourceRead.model_validate(source)


# --- Dictionary Terms / Concepts ---

@router.post(
    "/concepts",
    response_model=KnowledgeConceptDetail,
    status_code=status.HTTP_201_CREATED,
)
async def create_concept(
    concept_data: KnowledgeConceptCreate,
    db: DBSession,
    current_user: CurrentUser,
    org_id: UUID = Query(..., description="Organization ID"),
) -> KnowledgeConceptDetail:
    """Create a new dictionary concept."""
    await verify_org_access(org_id, current_user, db)

    # Check slug uniqueness
    result = await db.execute(
        select(KnowledgeConcept).where(
            KnowledgeConcept.org_id == org_id,
            KnowledgeConcept.slug == concept_data.slug,
        )
    )
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Concept slug already exists in org")

    from regis.db.models import ConceptOrigin
    concept = KnowledgeConcept(
        id=new_id(),
        org_id=org_id,
        **concept_data.model_dump(exclude={"initial_version", "initial_terms"}),
        origin=ConceptOrigin.HUMAN,
        status=ConceptStatus.CANDIDATE,
    )
    db.add(concept)

    # Create initial version
    from regis.db.models import ConceptVersion
    version_data = concept_data.initial_version or {}
    version = ConceptVersion(
        id=new_id(),
        concept_id=concept.id,
        version_no=1,
        created_by_kind=ConceptVersionCreatedBy.USER,
        created_by_id=str(current_user.id),
        status=ConceptVersionStatus.DRAFT,
        **version_data,
    )
    db.add(version)

    # Create initial terms
    if concept_data.initial_terms:
        from regis.db.models import ConceptTerm
        for term_data in concept_data.initial_terms:
            term_dict = term_data.model_dump()
            # Compute text_normalized from text
            if "text" in term_dict:
                term_dict["text_normalized"] = term_dict["text"].lower().strip()
            term = ConceptTerm(
                id=new_id(),
                concept_id=concept.id,
                **term_dict,
            )
            db.add(term)

    # Set as current version
    concept.current_version_id = version.id

    await db.commit()
    await db.refresh(concept)

    # Reload with relationships loaded
    return await _get_concept_detail(db, concept.id)


@router.get("/concepts", response_model=PaginatedResponse[KnowledgeConceptRead])
async def list_concepts(
    db: DBSession,
    current_user: CurrentUser,
    org_id: UUID = Query(..., description="Organization ID"),
    scope: KnowledgeScope | None = Query(None),
    concept_status: ConceptStatus | None = Query(None, alias="status"),
    kind: ConceptKind | None = Query(None),
    category: str | None = Query(None),
    q: str | None = Query(None, description="Search term"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> PaginatedResponse[KnowledgeConceptRead]:
    """List dictionary concepts with filtering."""
    await verify_org_access(org_id, current_user, db)

    stmt = select(KnowledgeConcept).where(KnowledgeConcept.org_id == org_id)
    if scope:
        stmt = stmt.where(KnowledgeConcept.scope == scope)
    if concept_status:
        stmt = stmt.where(KnowledgeConcept.status == concept_status)
    if kind:
        stmt = stmt.where(KnowledgeConcept.concept_kind == kind)
    if category:
        stmt = stmt.where(KnowledgeConcept.category == category)
    if q:
        # Join with terms for text search
        stmt = stmt.join(ConceptTerm).where(
            ConceptTerm.text_normalized.ilike(f"%{q.lower()}%")
        ).distinct()

    stmt = stmt.order_by(KnowledgeConcept.updated_at.desc())
    return await paginate(db, stmt, page, page_size, KnowledgeConceptRead)


@router.get("/concepts/{concept_id}", response_model=KnowledgeConceptDetail)
async def get_concept(
    concept_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    org_id: UUID = Query(..., description="Organization ID"),
) -> KnowledgeConceptDetail:
    """Get a concept with full details."""
    await verify_org_access(org_id, current_user, db)

    concept = await _get_concept_detail(db, concept_id)
    if not concept or concept.org_id != org_id:
        raise HTTPException(status_code=404, detail="Concept not found")
    return concept


@router.patch("/concepts/{concept_id}", response_model=KnowledgeConceptDetail)
async def update_concept(
    concept_id: UUID,
    concept_data: KnowledgeConceptUpdate,
    db: DBSession,
    current_user: CurrentUser,
    org_id: UUID = Query(..., description="Organization ID"),
) -> KnowledgeConceptDetail:
    """Update a concept (creates new version if content changes)."""
    await verify_org_access(org_id, current_user, db)

    concept = await db.get(KnowledgeConcept, concept_id)
    if not concept or concept.org_id != org_id:
        raise HTTPException(status_code=404, detail="Concept not found")

    for field, value in concept_data.model_dump(exclude_unset=True).items():
        setattr(concept, field, value)

    await db.commit()
    await db.refresh(concept)

    return await _get_concept_detail(db, concept_id)


@router.delete("/concepts/{concept_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_concept(
    concept_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    org_id: UUID = Query(..., description="Organization ID"),
) -> None:
    """Delete a concept (soft delete via status)."""
    await verify_org_access(org_id, current_user, db)

    concept = await db.get(KnowledgeConcept, concept_id)
    if not concept or concept.org_id != org_id:
        raise HTTPException(status_code=404, detail="Concept not found")
    concept.status = ConceptStatus.REJECTED
    await db.commit()


# --- Dictionary Suggestions ---

@router.get("/suggestions", response_model=DictionarySuggestionResponse)
async def get_dictionary_suggestions(
    db: DBSession,
    current_user: CurrentUser,
    org_id: UUID = Query(..., description="Organization ID"),
    prefix: str = Query(..., min_length=1, max_length=100),
    lang: ConceptTermLang = Query(ConceptTermLang.EN),
    limit: int = Query(10, ge=1, le=50),
    kinds: list[ConceptKind] | None = Query(None),
    categories: list[str] | None = Query(None),
) -> DictionarySuggestionResponse:
    """Get term suggestions for autocomplete."""
    await verify_org_access(org_id, current_user, db)

    stmt = (
        select(ConceptTerm, KnowledgeConcept)
        .join(KnowledgeConcept, ConceptTerm.concept_id == KnowledgeConcept.id)
        .where(
            KnowledgeConcept.org_id == org_id,
            KnowledgeConcept.status.in_([ConceptStatus.PUBLISHED, ConceptStatus.IN_REVIEW]),
            ConceptTerm.lang == lang,
            ConceptTerm.text_normalized.ilike(f"{prefix.lower()}%"),
        )
    )
    if kinds:
        stmt = stmt.where(KnowledgeConcept.concept_kind.in_(kinds))
    if categories:
        stmt = stmt.where(KnowledgeConcept.category.in_(categories))

    stmt = stmt.order_by(ConceptTerm.kind, func.length(ConceptTerm.text)).limit(limit)

    result = await db.execute(stmt)
    items = []
    for term, concept in result.all():
        items.append(
            DictionarySuggestionItem(
                concept_id=concept.id,
                concept_slug=concept.slug,
                concept_kind=concept.concept_kind,
                term_text=term.text,
                term_lang=term.lang,
                term_kind=term.kind,
                category=concept.category,
                scope=concept.scope,
            )
        )

    return DictionarySuggestionResponse(items=items)


# --- Review Queue ---

@router.get("/review", response_model=PaginatedResponse[ReviewTaskRead])
async def list_review_tasks(
    db: DBSession,
    current_user: CurrentUser,
    org_id: UUID = Query(..., description="Organization ID"),
    state: ReviewTaskState | None = Query(None),
    kind: ReviewTaskKind | None = Query(None),
    assigned_to_me: bool = Query(False),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> PaginatedResponse[ReviewTaskRead]:
    """List review tasks."""
    await verify_org_access(org_id, current_user, db)

    # Join through concept_version -> concept to filter by org
    stmt = (
        select(ReviewTask)
        .join(ConceptVersion, ReviewTask.concept_version_id == ConceptVersion.id)
        .join(KnowledgeConcept, ConceptVersion.concept_id == KnowledgeConcept.id)
        .where(KnowledgeConcept.org_id == org_id)
    )
    if state:
        stmt = stmt.where(ReviewTask.state == state)
    if kind:
        stmt = stmt.where(ReviewTask.kind == kind)
    if assigned_to_me:
        stmt = stmt.where(ReviewTask.assigned_to == current_user.id)

    stmt = stmt.order_by(ReviewTask.created_at.desc())
    return await paginate(db, stmt, page, page_size, ReviewTaskRead)


async def _get_concept_detail(db: AsyncSession, concept_id: UUID) -> KnowledgeConceptDetail | None:
    """Get concept with versions, terms, and tags."""
    from sqlalchemy import select
    from sqlalchemy.orm import selectinload
    from regis.api.schemas import (
        KnowledgeScope, ConceptKind, ConceptStatus, ConceptOrigin,
        ConceptTermRead, ConceptVersionRead
    )
    from regis.db.models import KnowledgeConcept, ConceptTag

    stmt = (
        select(KnowledgeConcept)
        .options(
            selectinload(KnowledgeConcept.current_version),
            selectinload(KnowledgeConcept.terms),
        )
        .where(KnowledgeConcept.id == concept_id)
    )
    result = await db.execute(stmt)
    concept = result.scalar_one_or_none()
    if not concept:
        return None

    # Get tags
    tags_result = await db.execute(
        select(ConceptTag.tag).where(ConceptTag.concept_id == concept_id)
    )
    tags = [row[0] for row in tags_result.all()]

    # Build detail manually to avoid greenlet issues with model_validate
    detail = KnowledgeConceptDetail(
        id=concept.id,
        org_id=concept.org_id,
        scope=KnowledgeScope(concept.scope),
        slug=concept.slug,
        category=concept.category,
        concept_kind=ConceptKind(concept.concept_kind),
        external_ids=concept.external_ids,
        canonical_key=concept.canonical_key,
        status=ConceptStatus(concept.status),
        origin=ConceptOrigin(concept.origin),
        current_version_id=concept.current_version_id,
        created_at=concept.created_at,
        updated_at=concept.updated_at,
        current_version=(
            ConceptVersionRead.model_validate(concept.current_version) if concept.current_version else None
        ),
        terms=[ConceptTermRead.model_validate(t) for t in concept.terms],
        tags=tags,
    )
    return detail


# Import model enums for internal use
from regis.db.models import (
    ConceptOrigin,
    ConceptVersion,
)