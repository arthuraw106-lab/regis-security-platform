"""Knowledge Graph API endpoints."""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from regis.api.deps import get_current_user, get_db
from regis.api.schemas import (
    ConceptKind,
    ConceptRelationshipCreate,
    ConceptRelationshipRead,
    ConceptStatus,
    KnowledgeConceptDetail,
    KnowledgeConceptRead,
    KnowledgeScope,
    PaginatedResponse,
    RelationshipConfidence,
    RelationshipStatus,
    RelationshipType,
)
from regis.core.ids import new_id
from regis.core.pagination import paginate
from regis.core.rbac import Permissions, require_permission
from regis.db.models import (
    ConceptRelationship,
    ConceptVersion,
    KnowledgeConcept,
    Membership,
    Organization,
)

router = APIRouter(prefix="/knowledge", tags=["knowledge-graph"])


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


# --- Concept Relationships ---

@router.post(
    "/concepts/{concept_id}/relationships",
    response_model=ConceptRelationshipRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_relationship(
    concept_id: UUID,
    rel_data: ConceptRelationshipCreate,
    db: DBSession,
    current_user: CurrentUser,
    org_id: UUID = Query(..., description="Organization ID"),
) -> ConceptRelationshipRead:
    """Create a relationship from this concept to another."""
    await verify_org_access(org_id, current_user, db)

    # Verify both concepts exist and belong to org
    from_concept = await db.get(KnowledgeConcept, concept_id)
    if not from_concept or from_concept.org_id != org_id:
        raise HTTPException(status_code=404, detail="Source concept not found")

    to_concept = await db.get(KnowledgeConcept, rel_data.to_concept_id)
    if not to_concept or to_concept.org_id != org_id:
        raise HTTPException(status_code=404, detail="Target concept not found")

    # Check for duplicate
    result = await db.execute(
        select(ConceptRelationship).where(
            ConceptRelationship.from_concept_id == concept_id,
            ConceptRelationship.to_concept_id == rel_data.to_concept_id,
            ConceptRelationship.rel_type == rel_data.rel_type,
        )
    )
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Relationship already exists")

    from regis.db.models import ConceptVersionCreatedByKind
    relationship = ConceptRelationship(
        id=new_id(),
        from_concept_id=concept_id,
        created_by_kind=ConceptVersionCreatedByKind.USER,
        **rel_data.model_dump(),
    )
    db.add(relationship)
    await db.commit()
    await db.refresh(relationship)
    return ConceptRelationshipRead.model_validate(relationship)


@router.get(
    "/concepts/{concept_id}/relationships",
    response_model=PaginatedResponse[ConceptRelationshipRead],
)
async def list_relationships(
    concept_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    org_id: UUID = Query(..., description="Organization ID"),
    direction: str = Query("outgoing", pattern="^(outgoing|incoming|both)$"),
    rel_type: RelationshipType | None = Query(None),
    rel_status: RelationshipStatus | None = Query(None, alias="status"),
    confidence: RelationshipConfidence | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
) -> PaginatedResponse[ConceptRelationshipRead]:
    """List relationships for a concept."""
    await verify_org_access(org_id, current_user, db)

    concept = await db.get(KnowledgeConcept, concept_id)
    if not concept or concept.org_id != org_id:
        raise HTTPException(status_code=404, detail="Concept not found")

    if direction == "outgoing":
        stmt = select(ConceptRelationship).where(ConceptRelationship.from_concept_id == concept_id)
    elif direction == "incoming":
        stmt = select(ConceptRelationship).where(ConceptRelationship.to_concept_id == concept_id)
    else:
        stmt = select(ConceptRelationship).where(
            or_(
                ConceptRelationship.from_concept_id == concept_id,
                ConceptRelationship.to_concept_id == concept_id,
            )
        )

    if rel_type:
        stmt = stmt.where(ConceptRelationship.rel_type == rel_type)
    if rel_status:
        stmt = stmt.where(ConceptRelationship.status == rel_status)
    if confidence:
        stmt = stmt.where(ConceptRelationship.confidence == confidence)

    stmt = stmt.order_by(ConceptRelationship.created_at.desc())
    return await paginate(db, stmt, page, page_size, ConceptRelationshipRead)


@router.patch(
    "/relationships/{relationship_id}",
    response_model=ConceptRelationshipRead,
)
async def update_relationship(
    relationship_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    org_id: UUID = Query(..., description="Organization ID"),
    status: RelationshipStatus | None = Query(None),
    confidence: RelationshipConfidence | None = Query(None),
    reviewed: bool = Query(False),
) -> ConceptRelationshipRead:
    """Update relationship status/confidence (review action)."""
    await verify_org_access(org_id, current_user, db)

    relationship = await db.get(ConceptRelationship, relationship_id)
    if not relationship:
        raise HTTPException(status_code=404, detail="Relationship not found")

    # Verify org access via concept
    from_concept = await db.get(KnowledgeConcept, relationship.from_concept_id)
    if not from_concept or from_concept.org_id != org_id:
        raise HTTPException(status_code=403, detail="Access denied")

    if status:
        relationship.status = status
    if confidence:
        relationship.confidence = confidence
    if reviewed:
        from regis.db.models import ConceptVersionCreatedByKind
        relationship.reviewed_by = str(current_user.id)
        relationship.created_by_kind = ConceptVersionCreatedByKind.USER  # mark as reviewed

    await db.commit()
    await db.refresh(relationship)
    return ConceptRelationshipRead.model_validate(relationship)


@router.delete("/relationships/{relationship_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_relationship(
    relationship_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    org_id: UUID = Query(..., description="Organization ID"),
) -> None:
    """Delete a relationship."""
    await verify_org_access(org_id, current_user, db)

    relationship = await db.get(ConceptRelationship, relationship_id)
    if not relationship:
        raise HTTPException(status_code=404, detail="Relationship not found")

    from_concept = await db.get(KnowledgeConcept, relationship.from_concept_id)
    if not from_concept or from_concept.org_id != org_id:
        raise HTTPException(status_code=403, detail="Access denied")

    await db.delete(relationship)
    await db.commit()


# --- Graph Traversal ---

@router.get("/graph/neighbors")
async def get_neighbors(
    concept_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    org_id: UUID = Query(..., description="Organization ID"),
    depth: int = Query(1, ge=1, le=3),
    rel_types: list[RelationshipType] | None = Query(None),
    direction: str = Query("both", pattern="^(outgoing|incoming|both)$"),
    min_confidence: RelationshipConfidence = Query(RelationshipConfidence.SUGGESTED),
    status_filter: RelationshipStatus = Query(RelationshipStatus.APPROVED),
    limit: int = Query(100, ge=1, le=500),
) -> dict[str, Any]:
    """Get neighbor concepts up to N hops (breadth-first)."""
    await verify_org_access(org_id, current_user, db)

    concept = await db.get(KnowledgeConcept, concept_id)
    if not concept or concept.org_id != org_id:
        raise HTTPException(status_code=404, detail="Concept not found")

    # Recursive CTE for graph traversal
    from sqlalchemy import text

    # Build rel_type filter
    rel_type_filter = ""
    if rel_types:
        types_str = ",".join(f"'{t.value}'" for t in rel_types)
        rel_type_filter = f"AND cr.rel_type IN ({types_str})"

    # Confidence ordering for min filter
    confidence_order = {
        RelationshipConfidence.AUTHORITATIVE: 3,
        RelationshipConfidence.CURATED: 2,
        RelationshipConfidence.SUGGESTED: 1,
    }
    min_conf_val = confidence_order[min_confidence]

    query = text(f"""
        WITH RECURSIVE graph_traversal AS (
            -- Base case: start concept
            SELECT
                kc.id,
                kc.slug,
                kc.concept_kind,
                kc.category,
                kc.scope,
                kc.status,
                0 as depth,
                ARRAY[]::uuid[] as path,
                NULL::uuid as via_relationship_id,
                NULL::text as via_rel_type
            FROM knowledge_concepts kc
            WHERE kc.id = :start_id

            UNION ALL

            -- Recursive step
            SELECT
                kc.id,
                kc.slug,
                kc.concept_kind,
                kc.category,
                kc.scope,
                kc.status,
                gt.depth + 1,
                gt.path || kc.id,
                cr.id as via_relationship_id,
                cr.rel_type
            FROM graph_traversal gt
            JOIN concept_relationships cr ON (
                {'cr.from_concept_id = gt.id' if direction in ('outgoing', 'both') else '1=0'}
                {' OR cr.to_concept_id = gt.id' if direction in ('incoming', 'both') else ''}
            )
            JOIN knowledge_concepts kc ON (
                kc.id = CASE
                    WHEN cr.from_concept_id = gt.id THEN cr.to_concept_id
                    ELSE cr.from_concept_id
                END
            )
            WHERE gt.depth < :depth
            AND kc.org_id = :org_id
            AND kc.status IN ('published', 'in_review')
            AND cr.status = :rel_status
            AND (
                cr.confidence = 'authoritative' AND {confidence_order[RelationshipConfidence.AUTHORITATIVE]} >= :min_conf
                OR cr.confidence = 'curated' AND {confidence_order[RelationshipConfidence.CURATED]} >= :min_conf
                OR cr.confidence = 'suggested' AND {confidence_order[RelationshipConfidence.SUGGESTED]} >= :min_conf
            )
            {rel_type_filter}
            AND NOT kc.id = ANY(gt.path)  -- avoid cycles
        )
        SELECT DISTINCT ON (id) id, slug, concept_kind, category, scope, status, depth, via_relationship_id, via_rel_type
        FROM graph_traversal
        WHERE depth > 0
        ORDER BY id, depth
        LIMIT :limit
    """)

    result = await db.execute(
        query,
        {
            "start_id": str(concept_id),
            "org_id": str(org_id),
            "depth": depth,
            "min_conf": min_conf_val,
            "rel_status": status_filter.value,
            "limit": limit,
        },
    )

    neighbors = []
    for row in result.all():
        neighbors.append({
            "concept_id": str(row.id),
            "slug": row.slug,
            "concept_kind": row.concept_kind,
            "category": row.category,
            "scope": row.scope,
            "status": row.status,
            "depth": row.depth,
            "via_relationship_id": str(row.via_relationship_id) if row.via_relationship_id else None,
            "via_rel_type": row.via_rel_type,
        })

    return {"concept_id": str(concept_id), "neighbors": neighbors, "count": len(neighbors)}


@router.get("/graph/path")
async def find_path(
    from_concept_id: UUID,
    to_concept_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    org_id: UUID = Query(..., description="Organization ID"),
    max_depth: int = Query(4, ge=1, le=6),
    rel_types: list[RelationshipType] | None = Query(None),
    status_filter: RelationshipStatus = Query(RelationshipStatus.APPROVED),
) -> dict[str, Any]:
    """Find shortest path between two concepts (BFS)."""
    await verify_org_access(org_id, current_user, db)

    from_concept = await db.get(KnowledgeConcept, from_concept_id)
    to_concept = await db.get(KnowledgeConcept, to_concept_id)
    if not from_concept or from_concept.org_id != org_id:
        raise HTTPException(status_code=404, detail="Source concept not found")
    if not to_concept or to_concept.org_id != org_id:
        raise HTTPException(status_code=404, detail="Target concept not found")

    from sqlalchemy import text

    rel_type_filter = ""
    if rel_types:
        types_str = ",".join(f"'{t.value}'" for t in rel_types)
        rel_type_filter = f"AND cr.rel_type IN ({types_str})"

    query = text(f"""
        WITH RECURSIVE bfs AS (
            SELECT
                kc.id,
                kc.slug,
                kc.concept_kind,
                ARRAY[kc.id] as path,
                ARRAY[]::uuid[] as rel_ids,
                ARRAY[]::text[] as rel_types,
                0 as depth
            FROM knowledge_concepts kc
            WHERE kc.id = :from_id

            UNION ALL

            SELECT
                kc.id,
                kc.slug,
                kc.concept_kind,
                bfs.path || kc.id,
                bfs.rel_ids || cr.id,
                bfs.rel_types || cr.rel_type,
                bfs.depth + 1
            FROM bfs
            JOIN concept_relationships cr ON cr.from_concept_id = bfs.id
            JOIN knowledge_concepts kc ON kc.id = cr.to_concept_id
            WHERE bfs.depth < :max_depth
            AND kc.org_id = :org_id
            AND kc.status IN ('published', 'in_review')
            AND cr.status = :rel_status
            {rel_type_filter}
            AND NOT kc.id = ANY(bfs.path)
        )
        SELECT path, rel_ids, rel_types, depth
        FROM bfs
        WHERE id = :to_id
        ORDER BY depth
        LIMIT 1
    """)

    result = await db.execute(
        query,
        {
            "from_id": str(from_concept_id),
            "to_id": str(to_concept_id),
            "org_id": str(org_id),
            "max_depth": max_depth,
            "rel_status": status_filter.value,
        },
    )

    row = result.first()
    if not row:
        return {"found": False, "path": [], "relationships": [], "depth": 0}

    path_concepts = []
    for i, cid in enumerate(row.path):
        c = await db.get(KnowledgeConcept, cid)
        if c:
            path_concepts.append({
                "concept_id": str(c.id),
                "slug": c.slug,
                "concept_kind": c.concept_kind,
            })

    return {
        "found": True,
        "path": path_concepts,
        "relationships": [
            {"relationship_id": str(rid), "rel_type": rtype}
            for rid, rtype in zip(row.rel_ids, row.rel_types)
        ],
        "depth": row.depth,
    }


# --- Duplicate Detection ---

@router.get("/duplicates")
async def find_duplicates(
    db: DBSession,
    current_user: CurrentUser,
    org_id: UUID = Query(..., description="Organization ID"),
    concept_id: UUID | None = Query(None),
    threshold: float = Query(0.85, ge=0.0, le=1.0),
    limit: int = Query(50, ge=1, le=200),
) -> dict[str, Any]:
    """Find potential duplicate concepts using trigram similarity on terms."""
    await verify_org_access(org_id, current_user, db)

    from sqlalchemy import text

    if concept_id:
        # Find duplicates for a specific concept
        query = text("""
            SELECT
                kc2.id as concept_id,
                kc2.slug,
                kc2.concept_kind,
                kc2.category,
                kc2.status,
                ct1.text as term1,
                ct2.text as term2,
                similarity(ct1.text_normalized, ct2.text_normalized) as sim_score
            FROM knowledge_concepts kc1
            JOIN concept_terms ct1 ON ct1.concept_id = kc1.id
            JOIN concept_terms ct2 ON ct2.lang = ct1.lang
            JOIN knowledge_concepts kc2 ON kc2.id = ct2.concept_id
            WHERE kc1.id = :concept_id
            AND kc2.id != kc1.id
            AND kc2.org_id = :org_id
            AND kc2.status IN ('published', 'in_review', 'candidate')
            AND similarity(ct1.text_normalized, ct2.text_normalized) >= :threshold
            ORDER BY sim_score DESC
            LIMIT :limit
        """)
        result = await db.execute(
            query,
            {"concept_id": str(concept_id), "org_id": str(org_id), "threshold": threshold, "limit": limit},
        )
    else:
        # Find all potential duplicate pairs in org
        query = text("""
            SELECT
                kc1.id as concept_id_1,
                kc1.slug as slug_1,
                kc2.id as concept_id_2,
                kc2.slug as slug_2,
                ct1.text as term_1,
                ct2.text as term_2,
                similarity(ct1.text_normalized, ct2.text_normalized) as sim_score
            FROM knowledge_concepts kc1
            JOIN concept_terms ct1 ON ct1.concept_id = kc1.id AND ct1.kind = 'preferred'
            JOIN concept_terms ct2 ON ct2.concept_id = kc2.id AND ct2.kind = 'preferred' AND ct2.lang = ct1.lang
            JOIN knowledge_concepts kc2 ON kc2.id = ct2.concept_id
            WHERE kc1.org_id = :org_id
            AND kc2.org_id = :org_id
            AND kc1.id < kc2.id
            AND kc1.status IN ('published', 'in_review', 'candidate')
            AND kc2.status IN ('published', 'in_review', 'candidate')
            AND similarity(ct1.text_normalized, ct2.text_normalized) >= :threshold
            ORDER BY sim_score DESC
            LIMIT :limit
        """)
        result = await db.execute(
            query,
            {"org_id": str(org_id), "threshold": threshold, "limit": limit},
        )

    duplicates = []
    for row in result.all():
        if concept_id:
            duplicates.append({
                "concept_id": str(row.concept_id),
                "slug": row.slug,
                "concept_kind": row.concept_kind,
                "category": row.category,
                "status": row.status,
                "matched_term": row.term2,
                "source_term": row.term1,
                "similarity": float(row.sim_score),
            })
        else:
            duplicates.append({
                "concept_1": {"id": str(row.concept_id_1), "slug": row.slug_1, "term": row.term_1},
                "concept_2": {"id": str(row.concept_id_2), "slug": row.slug_2, "term": row.term_2},
                "similarity": float(row.sim_score),
            })

    return {"duplicates": duplicates, "count": len(duplicates)}


# --- Concept Merge (creates review task) ---

@router.post("/concepts/{concept_id}/merge/{target_id}")
async def propose_merge(
    concept_id: UUID,
    target_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    org_id: UUID = Query(..., description="Organization ID"),
    reason: str = Query(..., min_length=10, max_length=1000),
) -> dict[str, Any]:
    """Propose merging two concepts (creates review task)."""
    await verify_org_access(org_id, current_user, db)

    concept = await db.get(KnowledgeConcept, concept_id)
    target = await db.get(KnowledgeConcept, target_id)
    if not concept or concept.org_id != org_id:
        raise HTTPException(status_code=404, detail="Source concept not found")
    if not target or target.org_id != org_id:
        raise HTTPException(status_code=404, detail="Target concept not found")
    if concept_id == target_id:
        raise HTTPException(status_code=400, detail="Cannot merge concept with itself")

    from regis.db.models import ReviewTask, ReviewTaskKind, ReviewTaskState, ConceptVersionCreatedByKind

    # Create review task for duplicate merge
    review_task = ReviewTask(
        id=new_id(),
        concept_version_id=concept.current_version_id,
        kind=ReviewTaskKind.DUPLICATE_MERGE,
        state=ReviewTaskState.OPEN,
        required_roles=["knowledge_curator", "technical_reviewer"],
        opened_by_kind=ConceptVersionCreatedByKind.USER,
        decision_note=None,
    )
    db.add(review_task)

    # Create knowledge flag
    from regis.db.models import KnowledgeFlag, KnowledgeFlagKind
    flag = KnowledgeFlag(
        id=new_id(),
        concept_id=concept_id,
        kind=KnowledgeFlagKind.POSSIBLE_DUPLICATE,
        details={
            "target_concept_id": str(target_id),
            "target_slug": target.slug,
            "proposed_by": str(current_user.id),
            "reason": reason,
        },
        detected_by=f"user:{current_user.id}",
    )
    db.add(flag)

    await db.commit()

    return {
        "review_task_id": str(review_task.id),
        "flag_id": str(flag.id),
        "message": "Merge proposal submitted for review",
    }