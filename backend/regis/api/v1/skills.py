"""Skills API endpoints."""

from __future__ import annotations

from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from regis.api.deps import CurrentUser, get_db, verify_project_access
from regis.api.schemas import UserRead
from regis.db.models import Skill, SkillCategory, SkillStatus
from regis.runtime.skill_validation import skill_validator, skill_activator
from regis.runtime.skills import skill_registry, register_first_party_skills, sync_skills_to_db, SkillManifest

router = APIRouter(tags=["skills"])


# ============================================================================
# Schemas
# ============================================================================

class SkillManifestSchema(BaseModel):
    """Skill manifest schema for API."""

    name: str
    version: str
    category: SkillCategory
    description: str
    parameters: dict
    returns: dict
    examples: list[dict] = []
    requires_approval: bool = False
    scope_definition: dict = {}
    allowed_tools: list[str] = []
    max_duration_ms: int = 300000
    max_tokens: int = 4096
    budget_usd: float = 1.0


class SkillCreate(BaseModel):
    """Create skill request."""

    name: str = Field(..., min_length=1, max_length=100)
    version: str = Field(..., min_length=1, max_length=50)
    category: SkillCategory = SkillCategory.CUSTOM
    description: str | None = None
    manifest: SkillManifestSchema
    source_code: str | None = None
    source_url: str | None = None
    approval_policy: str | None = "default"

    def validate_manifest(self) -> None:
        """Validate manifest using skill validator."""
        from regis.runtime.skills import SkillManifest
        manifest = SkillManifest(**self.manifest.model_dump())
        result = skill_validator.validate_skill_complete(manifest, self.source_code)
        if not result.valid:
            raise ValueError("; ".join(result.errors))


class SkillUpdate(BaseModel):
    """Update skill request."""

    description: str | None = None
    manifest: SkillManifestSchema | None = None
    source_code: str | None = None
    source_url: str | None = None
    approval_policy: str | None = None


class SkillRead(BaseModel):
    """Skill response."""

    id: str
    project_id: str
    name: str
    version: str
    category: SkillCategory
    description: str | None
    manifest: dict
    source_code: str | None
    source_url: str | None
    status: SkillStatus
    approved_at: datetime | None
    approved_by: str | None
    approval_policy: str | None
    deprecated_at: datetime | None
    deprecated_by: str | None
    deprecation_reason: str | None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class SkillListResponse(BaseModel):
    """Paginated skill list."""

    items: list[SkillRead]
    total: int
    page: int
    page_size: int


class SkillSyncResponse(BaseModel):
    """Skill sync response."""

    synced: int
    skills: list[str]


class SkillApprovalRequest(BaseModel):
    """Skill approval request."""

    action: str = Field(..., pattern="^(approve|reject|deprecate)$")
    reason: str | None = None


async def get_current_user_id(current_user: CurrentUser) -> str:
    """Get current user ID."""
    return str(current_user.id)


# ============================================================================
# Endpoints
# ============================================================================

@router.post("/sync", response_model=SkillSyncResponse)
async def sync_skills(
    project_id: str,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_db),
):
    """Sync first-party skills to project."""
    await verify_project_access(project_id, current_user, session)
    register_first_party_skills()
    count = await sync_skills_to_db(project_id)
    return SkillSyncResponse(synced=count, skills=skill_registry.list())


@router.post("", response_model=SkillRead, status_code=201)
async def create_skill(
    payload: SkillCreate,
    project_id: str,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_db),
):
    """Create a new skill definition."""
    await verify_project_access(project_id, current_user, session)
    # Validate manifest
    try:
        payload.validate_manifest()
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Check for duplicate
    result = await session.execute(
        select(Skill).where(
            Skill.project_id == project_id,
            Skill.name == payload.name,
            Skill.version == payload.version,
        )
    )
    if result.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Skill with this name and version already exists")

    skill = Skill(
        project_id=project_id,
        name=payload.name,
        version=payload.version,
        category=payload.category,
        description=payload.description,
        manifest=payload.manifest.model_dump(),
        source_code=payload.source_code,
        source_url=payload.source_url,
        status=SkillStatus.DRAFT,
        approval_policy=payload.approval_policy,
    )
    session.add(skill)
    await session.commit()
    await session.refresh(skill)

    return SkillRead.model_validate(skill)


@router.get("", response_model=SkillListResponse)
async def list_skills(
    project_id: str,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_db),
    category: SkillCategory | None = Query(None),
    status: SkillStatus | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    """List skills for project."""
    await verify_project_access(project_id, current_user, session)
    query = select(Skill).where(Skill.project_id == project_id)

    if category:
        query = query.where(Skill.category == category)
    if status:
        query = query.where(Skill.status == status)

    # Count total
    count_result = await session.execute(
        select(Skill.id).where(Skill.project_id == project_id)
    )
    total = len(count_result.scalars().all())

    # Paginate
    query = query.order_by(Skill.created_at.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)

    result = await session.execute(query)
    skills = result.scalars().all()

    return SkillListResponse(
        items=[SkillRead.model_validate(s) for s in skills],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{skill_id}", response_model=SkillRead)
async def get_skill(
    skill_id: str,
    project_id: str,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_db),
):
    """Get skill by ID."""
    await verify_project_access(project_id, current_user, session)
    result = await session.execute(
        select(Skill).where(Skill.id == skill_id, Skill.project_id == project_id)
    )
    skill = result.scalar_one_or_none()
    if not skill:
        raise HTTPException(status_code=404, detail="Skill not found")
    return SkillRead.model_validate(skill)


@router.patch("/{skill_id}", response_model=SkillRead)
async def update_skill(
    skill_id: str,
    payload: SkillUpdate,
    project_id: str,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_db),
):
    """Update skill (only in DRAFT status)."""
    await verify_project_access(project_id, current_user, session)
    result = await session.execute(
        select(Skill).where(Skill.id == skill_id, Skill.project_id == project_id)
    )
    skill = result.scalar_one_or_none()
    if not skill:
        raise HTTPException(status_code=404, detail="Skill not found")

    if skill.status != SkillStatus.DRAFT:
        raise HTTPException(status_code=400, detail="Only DRAFT skills can be updated")

    if payload.description is not None:
        skill.description = payload.description
    if payload.manifest is not None:
        skill.manifest = payload.manifest.model_dump()
    if payload.source_code is not None:
        skill.source_code = payload.source_code
    if payload.source_url is not None:
        skill.source_url = payload.source_url
    if payload.approval_policy is not None:
        skill.approval_policy = payload.approval_policy

    await session.commit()
    await session.refresh(skill)
    return SkillRead.model_validate(skill)


@router.post("/{skill_id}/approval", response_model=SkillRead)
async def request_skill_approval(
    skill_id: str,
    project_id: str,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_db),
):
    """Submit skill for approval."""
    await verify_project_access(project_id, current_user, session)
    result = await session.execute(
        select(Skill).where(Skill.id == skill_id, Skill.project_id == project_id)
    )
    skill = result.scalar_one_or_none()
    if not skill:
        raise HTTPException(status_code=404, detail="Skill not found")

    if skill.status != SkillStatus.DRAFT:
        raise HTTPException(status_code=400, detail="Only DRAFT skills can be submitted for approval")

    skill.status = SkillStatus.PENDING_APPROVAL
    await session.commit()
    await session.refresh(skill)
    return SkillRead.model_validate(skill)


@router.post("/{skill_id}/approval/decide", response_model=SkillRead)
async def decide_skill_approval(
    skill_id: str,
    payload: SkillApprovalRequest,
    project_id: str,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_db),
):
    """Approve/reject/deprecate a skill."""
    from datetime import datetime, timezone

    await verify_project_access(project_id, current_user, session)
    result = await session.execute(
        select(Skill).where(Skill.id == skill_id, Skill.project_id == project_id)
    )
    skill = result.scalar_one_or_none()
    if not skill:
        raise HTTPException(status_code=404, detail="Skill not found")

    if payload.action == "approve":
        if skill.status not in (SkillStatus.DRAFT, SkillStatus.PENDING_APPROVAL):
            raise HTTPException(status_code=400, detail="Skill not in approvable state")
        skill.status = SkillStatus.APPROVED
        skill.approved_at = datetime.now(timezone.utc)
        skill.approved_by = str(current_user.id)
    elif payload.action == "reject":
        if skill.status != SkillStatus.PENDING_APPROVAL:
            raise HTTPException(status_code=400, detail="Skill not pending approval")
        skill.status = SkillStatus.REJECTED
    elif payload.action == "deprecate":
        if skill.status != SkillStatus.APPROVED:
            raise HTTPException(status_code=400, detail="Only approved skills can be deprecated")
        skill.status = SkillStatus.DEPRECATED
        skill.deprecated_at = datetime.now(timezone.utc)
        skill.deprecated_by = str(current_user.id)
        skill.deprecation_reason = payload.reason

    await session.commit()
    await session.refresh(skill)
    return SkillRead.model_validate(skill)


@router.delete("/{skill_id}", status_code=204)
async def delete_skill(
    skill_id: str,
    project_id: str,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_db),
):
    """Delete a skill (only DRAFT or REJECTED)."""
    await verify_project_access(project_id, current_user, session)
    result = await session.execute(
        select(Skill).where(Skill.id == skill_id, Skill.project_id == project_id)
    )
    skill = result.scalar_one_or_none()
    if not skill:
        raise HTTPException(status_code=404, detail="Skill not found")

    if skill.status not in (SkillStatus.DRAFT, SkillStatus.REJECTED):
        raise HTTPException(status_code=400, detail="Only DRAFT or REJECTED skills can be deleted")

    await session.delete(skill)
    await session.commit()


# ============================================================================
# Activation endpoints
# ============================================================================

@router.post("/{skill_id}/activate", response_model=SkillRead)
async def activate_skill(
    skill_id: str,
    project_id: str,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_db),
):
    """Activate a skill (make it available for execution)."""
    await verify_project_access(project_id, current_user, session)
    result = await session.execute(
        select(Skill).where(Skill.id == skill_id, Skill.project_id == project_id)
    )
    skill = result.scalar_one_or_none()
    if not skill:
        raise HTTPException(status_code=404, detail="Skill not found")

    can_activate, reason = await skill_activator.can_activate(skill)
    if not can_activate:
        raise HTTPException(status_code=400, detail=reason)

    # APPROVED skills are already active; this is a no-op but returns success
    return SkillRead.model_validate(skill)


@router.post("/{skill_id}/deactivate", response_model=SkillRead)
async def deactivate_skill(
    skill_id: str,
    project_id: str,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_db),
    reason: str = "Deactivated by user",
):
    """Deactivate a skill (mark as deprecated)."""
    await verify_project_access(project_id, current_user, session)
    result = await session.execute(
        select(Skill).where(Skill.id == skill_id, Skill.project_id == project_id)
    )
    skill = result.scalar_one_or_none()
    if not skill:
        raise HTTPException(status_code=404, detail="Skill not found")

    if skill.status != SkillStatus.APPROVED:
        raise HTTPException(status_code=400, detail="Only APPROVED skills can be deactivated")

    from datetime import datetime, timezone
    skill.status = SkillStatus.DEPRECATED
    skill.deprecated_at = datetime.now(timezone.utc)
    skill.deprecated_by = str(current_user.id)
    skill.deprecation_reason = reason

    await session.commit()
    await session.refresh(skill)
    return SkillRead.model_validate(skill)


@router.get("/active/list", response_model=SkillListResponse)
async def list_active_skills(
    project_id: str,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_db),
    category: SkillCategory | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    """List all active (approved, not deprecated) skills."""
    await verify_project_access(project_id, current_user, session)
    skills = await skill_activator.get_active_skills(project_id, category)

    # Paginate
    total = len(skills)
    start = (page - 1) * page_size
    end = start + page_size
    paginated = skills[start:end]

    return SkillListResponse(
        items=[SkillRead.model_validate(s) for s in paginated],
        total=total,
        page=page,
        page_size=page_size,
    )


# ============================================================================
# Registry endpoints (for runtime discovery)
# ============================================================================

@router.get("/registry/list", response_model=list[str])
async def list_registry_skills(
    project_id: str,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_db),
):
    """List all registered skill executors."""
    await verify_project_access(project_id, current_user, session)
    register_first_party_skills()
    return skill_registry.list()


@router.get("/registry/{skill_name}/manifest", response_model=SkillManifestSchema)
async def get_registry_manifest(
    skill_name: str,
    project_id: str,
    current_user: CurrentUser,
    session: AsyncSession = Depends(get_db),
):
    """Get manifest for a registered skill."""
    await verify_project_access(project_id, current_user, session)
    register_first_party_skills()
    manifest = skill_registry.get_manifest(skill_name)
    if not manifest:
        raise HTTPException(status_code=404, detail="Skill not found in registry")
    return SkillManifestSchema(**manifest.__dict__)