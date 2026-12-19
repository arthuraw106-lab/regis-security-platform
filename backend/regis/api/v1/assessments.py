"""Assessment, findings, and reports API endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from regis.api.deps import get_db, get_current_user
from regis.api.schemas import PaginatedResponse, UserRead
from regis.core.pagination import paginate
from regis.core.rbac import Permissions, require_project_permission
from regis.db import (
    Assessment,
    AssessmentKind,
    AssessmentStage,
    AssessmentStatus,
    AssessmentTemplate,
    AnalyzerPlugin,
    ConfidenceLevel,
    Evidence,
    EvidenceType,
    Finding,
    FindingLink,
    FindingLinkType,
    FindingOrigin,
    FindingReference,
    FindingSeverity,
    FindingStatus,
    FindingTaskLink,
    FindingVersion,
    Project,
    ReferenceKind,
    Report,
    ReportFormat,
    ReportSection,
    ReportSectionKind,
    ReportStatus,
    SeverityBasis,
    VerificationStatus,
    VulnRefStatus,
    VulnerabilityReference,
)

router = APIRouter(prefix="/assessments", tags=["assessments"])


# ============================================================================
# Schemas
# ============================================================================

class AssessmentTemplateCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: str | None = None
    kind: AssessmentKind
    template_spec: dict = Field(default_factory=dict)
    required_approvers: list[str] = Field(default_factory=list)
    default_budget_usd: float | None = None
    default_timeout_ms: int = 3600000


class AssessmentTemplateUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = None
    template_spec: dict | None = None
    required_approvers: list[str] | None = None
    default_budget_usd: float | None = None
    default_timeout_ms: int | None = None
    is_active: bool | None = None


class AssessmentTemplateRead(BaseModel):
    id: str
    org_id: str
    name: str
    description: str | None
    kind: AssessmentKind
    template_spec: dict
    required_approvers: list[str]
    default_budget_usd: float | None
    default_timeout_ms: int
    version: int
    is_active: bool
    created_by: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class AssessmentCreate(BaseModel):
    template_id: str
    asset_id: str | None = None
    name: str = Field(..., min_length=1, max_length=200)
    description: str | None = None
    scope: dict = Field(default_factory=dict)
    plan_snapshot: dict = Field(default_factory=dict)
    budget_usd: float | None = None
    tags: list[str] = Field(default_factory=list)


class AssessmentUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = None
    scope: dict | None = None
    plan_snapshot: dict | None = None
    budget_usd: float | None = None
    tags: list[str] | None = None
    status: AssessmentStatus | None = None


class AssessmentRead(BaseModel):
    id: str
    org_id: str
    project_id: str
    template_id: str
    asset_id: str | None
    name: str
    description: str | None
    kind: AssessmentKind
    status: AssessmentStatus
    scope: dict
    plan_snapshot: dict
    task_run_id: str | None
    budget_usd: float | None
    budget_used_usd: float
    started_at: datetime | None
    completed_at: datetime | None
    scope_approved_by: str | None
    scope_approved_at: datetime | None
    plan_approved_by: str | None
    plan_approved_at: datetime | None
    tags: list[str]
    created_by: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class FindingCreate(BaseModel):
    assessment_id: str
    title: str = Field(..., min_length=1, max_length=500)
    description: str
    severity: FindingSeverity
    cwe_id: str | None = None
    capec_id: str | None = None
    cvss_vector: str | None = None
    cvss_score: float | None = None
    file_path: str | None = None
    line_start: int | None = None
    line_end: int | None = None
    function_name: str | None = None
    fingerprint: str
    confidence: float = Field(default=0.5, ge=0, le=1)
    tags: list[str] = Field(default_factory=list)
    finding_metadata: dict = Field(default_factory=dict)
    remediation_summary: str | None = None
    remediation_effort: str | None = None
    remediation_due: str | None = None


class FindingUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=500)
    description: str | None = None
    severity: FindingSeverity | None = None
    status: FindingStatus | None = None
    cwe_id: str | None = None
    capec_id: str | None = None
    cvss_vector: str | None = None
    cvss_score: float | None = None
    file_path: str | None = None
    line_start: int | None = None
    line_end: int | None = None
    function_name: str | None = None
    confidence: float | None = Field(None, ge=0, le=1)
    tags: list[str] | None = None
    finding_metadata: dict | None = None
    remediation_summary: str | None = None
    remediation_effort: str | None = None
    remediation_due: str | None = None
    verification_note: str | None = None
    triage_note: str | None = None


class FindingRead(BaseModel):
    id: str
    org_id: str
    project_id: str
    assessment_id: str
    task_run_id: str | None
    node_id: str | None
    attempt_id: str | None
    title: str
    description: str
    severity: FindingSeverity
    status: FindingStatus
    cwe_id: str | None
    capec_id: str | None
    cvss_vector: str | None
    cvss_score: float | None
    file_path: str | None
    line_start: int | None
    line_end: int | None
    function_name: str | None
    fingerprint: str
    duplicate_of_id: str | None
    verified_by: str | None
    verified_at: str | None
    verification_note: str | None
    triaged_by: str | None
    triaged_at: str | None
    triage_note: str | None
    remediation_summary: str | None
    remediation_effort: str | None
    remediation_due: str | None
    confidence: float
    tags: list[str]
    finding_metadata: dict
    created_at: str
    updated_at: str

    class Config:
        from_attributes = True


class EvidenceCreate(BaseModel):
    finding_id: str
    type: EvidenceType
    content: str | None = None
    url: str | None = None
    mime_type: str | None = None
    size_bytes: int | None = None
    description: str | None = None
    sort_order: int = 0


class EvidenceUpdate(BaseModel):
    type: EvidenceType | None = None
    content: str | None = None
    url: str | None = None
    description: str | None = None
    sort_order: int | None = None
    redacted_content: str | None = None
    is_redacted: bool | None = None
    redaction_note: str | None = None


class EvidenceRead(BaseModel):
    id: str
    org_id: str
    finding_id: str
    type: EvidenceType
    content: str | None
    content_hash: str | None
    redacted_content: str | None
    is_redacted: bool
    redaction_note: str | None
    url: str | None
    mime_type: str | None
    size_bytes: int | None
    description: str | None
    sort_order: int
    uploaded_by: str
    created_at: str
    updated_at: str

    class Config:
        from_attributes = True


class ReportCreate(BaseModel):
    assessment_id: str
    title: str = Field(..., min_length=1, max_length=500)
    format: ReportFormat = ReportFormat.MARKDOWN
    content_md: str | None = None
    content_html: str | None = None
    included_finding_ids: list[str] = Field(default_factory=list)
    generation_metadata: dict = Field(default_factory=dict)


class ReportUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=500)
    status: ReportStatus | None = None
    format: ReportFormat | None = None
    content_md: str | None = None
    content_html: str | None = None
    included_finding_ids: list[str] | None = None
    generation_metadata: dict | None = None


class ReportRead(BaseModel):
    id: str
    org_id: str
    project_id: str
    assessment_id: str
    title: str
    version: int
    status: ReportStatus
    format: ReportFormat
    content_md: str | None
    content_html: str | None
    blob_ref: str | None
    included_finding_ids: list[str]
    findings_by_severity: dict[str, int]
    findings_by_status: dict[str, int]
    reviewed_by: str | None
    reviewed_at: str | None
    approved_by: str | None
    approved_at: str | None
    released_by: str | None
    released_at: str | None
    generated_by: str
    generation_metadata: dict
    created_at: str
    updated_at: str

    class Config:
        from_attributes = True


class AnalyzerPluginCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: str | None = None
    kind: AssessmentKind
    entry_point: str = Field(..., min_length=1, max_length=500)
    config_schema: dict = Field(default_factory=dict)
    default_config: dict = Field(default_factory=dict)
    required_skills: list[str] = Field(default_factory=list)
    supported_languages: list[str] = Field(default_factory=list)
    version: str = "1.0.0"


class AnalyzerPluginUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = None
    entry_point: str | None = None
    config_schema: dict | None = None
    default_config: dict | None = None
    required_skills: list[str] | None = None
    supported_languages: list[str] | None = None
    is_active: bool | None = None


class AnalyzerPluginRead(BaseModel):
    id: str
    org_id: str
    name: str
    description: str | None
    kind: AssessmentKind
    entry_point: str
    config_schema: dict
    default_config: dict
    required_skills: list[str]
    supported_languages: list[str]
    is_active: bool
    version: str
    created_at: str
    updated_at: str

    class Config:
        from_attributes = True


# ============================================================================
# Helpers
# ============================================================================

async def get_org_id_for_project(db: AsyncSession, project_id: str) -> str:
    """Get org_id for a project."""
    result = await db.execute(select(Project.org_id).where(Project.id == project_id))
    org_id = result.scalar_one_or_none()
    if not org_id:
        raise HTTPException(status_code=404, detail="Project not found")
    return str(org_id)


# ============================================================================
# Assessment Templates (Org-scoped)
# ============================================================================

@router.post(
    "/templates",
    response_model=AssessmentTemplateRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_assessment_template(
    data: AssessmentTemplateCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.ASSESSMENT_TEMPLATE_CREATE))],
) -> AssessmentTemplate:
    """Create a new assessment template."""
    # Get org_id from user's membership (for now, use first org)
    # In practice, this would come from org_id in path or body
    from regis.db.models import Membership
    result = await db.execute(select(Membership.org_id).where(Membership.user_id == current_user.id).limit(1))
    org_id = result.scalar_one_or_none()
    if not org_id:
        raise HTTPException(status_code=400, detail="User not a member of any organization")

    template = AssessmentTemplate(
        org_id=org_id,
        name=data.name,
        description=data.description,
        kind=data.kind,
        template_spec=data.template_spec,
        required_approvers=data.required_approvers,
        default_budget_usd=data.default_budget_usd,
        default_timeout_ms=data.default_timeout_ms,
        created_by=str(current_user.id),
    )
    db.add(template)
    await db.commit()
    await db.refresh(template)
    return template


@router.get("/templates", response_model=list[AssessmentTemplateRead])
async def list_assessment_templates(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.ASSESSMENT_TEMPLATE_READ))],
    kind: AssessmentKind | None = Query(None),
    is_active: bool | None = Query(None),
) -> list[AssessmentTemplate]:
    """List assessment templates for the organization."""
    from regis.db.models import Membership
    result = await db.execute(select(Membership.org_id).where(Membership.user_id == current_user.id).limit(1))
    org_id = result.scalar_one_or_none()
    if not org_id:
        raise HTTPException(status_code=400, detail="User not a member of any organization")

    stmt = select(AssessmentTemplate).where(AssessmentTemplate.org_id == org_id)
    if kind:
        stmt = stmt.where(AssessmentTemplate.kind == kind)
    if is_active is not None:
        stmt = stmt.where(AssessmentTemplate.is_active == is_active)
    stmt = stmt.order_by(desc(AssessmentTemplate.created_at))
    result = await db.execute(stmt)
    return list(result.scalars().all())


@router.get("/templates/{template_id}", response_model=AssessmentTemplateRead)
async def get_assessment_template(
    template_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.ASSESSMENT_TEMPLATE_READ))],
) -> AssessmentTemplate:
    """Get an assessment template by ID."""
    from regis.db.models import Membership
    result = await db.execute(select(Membership.org_id).where(Membership.user_id == current_user.id).limit(1))
    org_id = result.scalar_one_or_none()
    if not org_id:
        raise HTTPException(status_code=400, detail="User not a member of any organization")

    stmt = select(AssessmentTemplate).where(
        AssessmentTemplate.id == template_id,
        AssessmentTemplate.org_id == org_id,
    )
    result = await db.execute(stmt)
    template = result.scalar_one_or_none()
    if not template:
        raise HTTPException(status_code=404, detail="Assessment template not found")
    return template


@router.patch("/templates/{template_id}", response_model=AssessmentTemplateRead)
async def update_assessment_template(
    template_id: str,
    data: AssessmentTemplateUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.ASSESSMENT_TEMPLATE_UPDATE))],
) -> AssessmentTemplate:
    """Update an assessment template (org admin only)."""
    from regis.db.models import Membership
    result = await db.execute(select(Membership.org_id).where(Membership.user_id == current_user.id).limit(1))
    org_id = result.scalar_one_or_none()
    if not org_id:
        raise HTTPException(status_code=400, detail="User not a member of any organization")

    stmt = select(AssessmentTemplate).where(
        AssessmentTemplate.id == template_id,
        AssessmentTemplate.org_id == org_id,
    )
    result = await db.execute(stmt)
    template = result.scalar_one_or_none()
    if not template:
        raise HTTPException(status_code=404, detail="Assessment template not found")

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(template, field, value)

    await db.commit()
    await db.refresh(template)
    return template


@router.delete("/templates/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_assessment_template(
    template_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.ASSESSMENT_TEMPLATE_DELETE))],
) -> None:
    """Delete an assessment template (org admin only)."""
    from regis.db.models import Membership
    result = await db.execute(select(Membership.org_id).where(Membership.user_id == current_user.id).limit(1))
    org_id = result.scalar_one_or_none()
    if not org_id:
        raise HTTPException(status_code=400, detail="User not a member of any organization")

    stmt = select(AssessmentTemplate).where(
        AssessmentTemplate.id == template_id,
        AssessmentTemplate.org_id == org_id,
    )
    result = await db.execute(stmt)
    template = result.scalar_one_or_none()
    if not template:
        raise HTTPException(status_code=404, detail="Assessment template not found")

    await db.delete(template)
    await db.commit()


# ============================================================================
# Assessments (Project-scoped)
# ============================================================================

@router.post("", response_model=AssessmentRead, status_code=status.HTTP_201_CREATED)
async def create_assessment(
    project_id: str,
    data: AssessmentCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.ASSESSMENT_CREATE))],
) -> Assessment:
    """Create a new assessment."""
    org_id = await get_org_id_for_project(db, project_id)

    # Verify template belongs to org
    stmt = select(AssessmentTemplate).where(
        AssessmentTemplate.id == data.template_id,
        AssessmentTemplate.org_id == org_id,
    )
    result = await db.execute(stmt)
    template = result.scalar_one_or_none()
    if not template:
        raise HTTPException(status_code=404, detail="Assessment template not found")

    assessment = Assessment(
        org_id=org_id,
        project_id=project_id,
        template_id=data.template_id,
        asset_id=data.asset_id,
        name=data.name,
        description=data.description,
        kind=template.kind,
        scope=data.scope,
        plan_snapshot=data.plan_snapshot,
        budget_usd=data.budget_usd,
        tags=data.tags,
        created_by=str(current_user.id),
    )
    db.add(assessment)
    await db.commit()
    await db.refresh(assessment)
    return assessment


@router.get("", response_model=PaginatedResponse[AssessmentRead])
async def list_assessments(
    project_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.ASSESSMENT_READ))],
    status: AssessmentStatus | None = Query(None),
    kind: AssessmentKind | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> dict[str, Any]:
    """List assessments for the project."""
    stmt = select(Assessment).where(Assessment.project_id == project_id)
    if status:
        stmt = stmt.where(Assessment.status == status)
    if kind:
        stmt = stmt.where(Assessment.kind == kind)

    stmt = stmt.order_by(desc(Assessment.created_at))
    return await paginate(db, stmt, page, page_size, AssessmentRead)


@router.get("/{assessment_id}", response_model=AssessmentRead)
async def get_assessment(
    project_id: str,
    assessment_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.ASSESSMENT_READ))],
) -> Assessment:
    """Get an assessment by ID."""
    stmt = select(Assessment).where(
        Assessment.id == assessment_id,
        Assessment.project_id == project_id,
    )
    result = await db.execute(stmt)
    assessment = result.scalar_one_or_none()
    if not assessment:
        raise HTTPException(status_code=404, detail="Assessment not found")
    return assessment


@router.patch("/{assessment_id}", response_model=AssessmentRead)
async def update_assessment(
    project_id: str,
    assessment_id: str,
    data: AssessmentUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.ASSESSMENT_UPDATE))],
) -> Assessment:
    """Update an assessment."""
    stmt = select(Assessment).where(
        Assessment.id == assessment_id,
        Assessment.project_id == project_id,
    )
    result = await db.execute(stmt)
    assessment = result.scalar_one_or_none()
    if not assessment:
        raise HTTPException(status_code=404, detail="Assessment not found")

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(assessment, field, value)

    await db.commit()
    await db.refresh(assessment)
    return assessment


@router.delete("/{assessment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_assessment(
    project_id: str,
    assessment_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.ASSESSMENT_DELETE))],
) -> None:
    """Delete an assessment (org admin only)."""
    stmt = select(Assessment).where(
        Assessment.id == assessment_id,
        Assessment.project_id == project_id,
    )
    result = await db.execute(stmt)
    assessment = result.scalar_one_or_none()
    if not assessment:
        raise HTTPException(status_code=404, detail="Assessment not found")

    await db.delete(assessment)
    await db.commit()


@router.post("/{assessment_id}/approve-scope", response_model=AssessmentRead)
async def approve_assessment_scope(
    project_id: str,
    assessment_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.ASSESSMENT_APPROVE_SCOPE))],
) -> Assessment:
    """Approve assessment scope."""
    stmt = select(Assessment).where(
        Assessment.id == assessment_id,
        Assessment.project_id == project_id,
    )
    result = await db.execute(stmt)
    assessment = result.scalar_one_or_none()
    if not assessment:
        raise HTTPException(status_code=404, detail="Assessment not found")

    if assessment.status != AssessmentStatus.SCOPE_APPROVAL:
        raise HTTPException(status_code=400, detail="Assessment is not in scope approval state")

    from datetime import datetime, timezone
    assessment.status = AssessmentStatus.PLANNING
    assessment.scope_approved_by = str(current_user.id)
    assessment.scope_approved_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(assessment)
    return assessment


@router.post("/{assessment_id}/approve-plan", response_model=AssessmentRead)
async def approve_assessment_plan(
    project_id: str,
    assessment_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.ASSESSMENT_APPROVE_PLAN))],
) -> Assessment:
    """Approve assessment plan and start execution."""
    stmt = select(Assessment).where(
        Assessment.id == assessment_id,
        Assessment.project_id == project_id,
    )
    result = await db.execute(stmt)
    assessment = result.scalar_one_or_none()
    if not assessment:
        raise HTTPException(status_code=404, detail="Assessment not found")

    if assessment.status != AssessmentStatus.PLAN_APPROVAL:
        raise HTTPException(status_code=400, detail="Assessment is not in plan approval state")

    from datetime import datetime, timezone
    assessment.status = AssessmentStatus.RUNNING
    assessment.plan_approved_by = str(current_user.id)
    assessment.plan_approved_at = datetime.now(timezone.utc)
    assessment.started_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(assessment)
    return assessment


# ============================================================================
# Findings (Project-scoped, but linked to assessment)
# ============================================================================

@router.post("/findings", response_model=FindingRead, status_code=status.HTTP_201_CREATED)
async def create_finding(
    project_id: str,
    data: FindingCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.FINDING_CREATE))],
) -> Finding:
    """Create a new finding."""
    org_id = await get_org_id_for_project(db, project_id)

    # Verify assessment belongs to project
    stmt = select(Assessment).where(
        Assessment.id == data.assessment_id,
        Assessment.project_id == project_id,
    )
    result = await db.execute(stmt)
    assessment = result.scalar_one_or_none()
    if not assessment:
        raise HTTPException(status_code=404, detail="Assessment not found")

    # Check for duplicate fingerprint
    stmt = select(Finding).where(
        Finding.assessment_id == data.assessment_id,
        Finding.fingerprint == data.fingerprint,
    )
    result = await db.execute(stmt)
    existing = result.scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=409, detail="Finding with this fingerprint already exists")

    finding = Finding(
        org_id=org_id,
        project_id=project_id,
        assessment_id=data.assessment_id,
        title=data.title,
        description=data.description,
        severity=data.severity,
        cwe_id=data.cwe_id,
        capec_id=data.capec_id,
        cvss_vector=data.cvss_vector,
        cvss_score=data.cvss_score,
        file_path=data.file_path,
        line_start=data.line_start,
        line_end=data.line_end,
        function_name=data.function_name,
        fingerprint=data.fingerprint,
        confidence=data.confidence,
        tags=data.tags,
        finding_metadata=data.finding_metadata,
        remediation_summary=data.remediation_summary,
        remediation_effort=data.remediation_effort,
        remediation_due=data.remediation_due,
        status=FindingStatus.AI_PROPOSED,
    )
    db.add(finding)
    await db.commit()
    await db.refresh(finding)
    return finding


@router.get("/findings", response_model=PaginatedResponse[FindingRead])
async def list_findings(
    project_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.FINDING_READ))],
    assessment_id: str | None = Query(None),
    status: FindingStatus | None = Query(None),
    severity: FindingSeverity | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> dict[str, Any]:
    """List findings for the project."""
    stmt = select(Finding).where(Finding.project_id == project_id)
    if assessment_id:
        stmt = stmt.where(Finding.assessment_id == assessment_id)
    if status:
        stmt = stmt.where(Finding.status == status)
    if severity:
        stmt = stmt.where(Finding.severity == severity)

    stmt = stmt.order_by(desc(Finding.created_at))
    return await paginate(db, stmt, page, page_size, FindingRead)


@router.get("/findings/{finding_id}", response_model=FindingRead)
async def get_finding(
    project_id: str,
    finding_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.FINDING_READ))],
) -> Finding:
    """Get a finding by ID."""
    stmt = select(Finding).where(
        Finding.id == finding_id,
        Finding.project_id == project_id,
    )
    result = await db.execute(stmt)
    finding = result.scalar_one_or_none()
    if not finding:
        raise HTTPException(status_code=404, detail="Finding not found")
    return finding


@router.patch("/findings/{finding_id}", response_model=FindingRead)
async def update_finding(
    project_id: str,
    finding_id: str,
    data: FindingUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.FINDING_UPDATE))],
) -> Finding:
    """Update a finding."""
    stmt = select(Finding).where(
        Finding.id == finding_id,
        Finding.project_id == project_id,
    )
    result = await db.execute(stmt)
    finding = result.scalar_one_or_none()
    if not finding:
        raise HTTPException(status_code=404, detail="Finding not found")

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        if field == "finding_metadata":  # Map to model field
            field = "finding_metadata"
        setattr(finding, field, value)

    await db.commit()
    await db.refresh(finding)
    return finding


@router.delete("/findings/{finding_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_finding(
    project_id: str,
    finding_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.FINDING_DELETE))],
) -> None:
    """Delete a finding (org admin only)."""
    stmt = select(Finding).where(
        Finding.id == finding_id,
        Finding.project_id == project_id,
    )
    result = await db.execute(stmt)
    finding = result.scalar_one_or_none()
    if not finding:
        raise HTTPException(status_code=404, detail="Finding not found")

    await db.delete(finding)
    await db.commit()


@router.post("/findings/{finding_id}/verify", response_model=FindingRead)
async def verify_finding(
    project_id: str,
    finding_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.FINDING_VERIFY))],
    verification_note: str | None = None,
) -> Finding:
    """Verify a finding (move from VERIFICATION_PENDING to VERIFIED)."""
    stmt = select(Finding).where(
        Finding.id == finding_id,
        Finding.project_id == project_id,
    )
    result = await db.execute(stmt)
    finding = result.scalar_one_or_none()
    if not finding:
        raise HTTPException(status_code=404, detail="Finding not found")

    if finding.status != FindingStatus.VERIFICATION_PENDING:
        raise HTTPException(status_code=400, detail="Finding is not in verification pending state")

    from datetime import datetime, timezone
    finding.status = FindingStatus.VERIFIED
    finding.verified_by = str(current_user.id)
    finding.verified_at = datetime.now(timezone.utc)
    if verification_note:
        finding.verification_note = verification_note

    await db.commit()
    await db.refresh(finding)
    return finding


@router.post("/findings/{finding_id}/triage", response_model=FindingRead)
async def triage_finding(
    project_id: str,
    finding_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.FINDING_TRIAGE))],
    triage_note: str | None = None,
    new_status: FindingStatus = FindingStatus.TRIAGED,
) -> Finding:
    """Triage a finding (move from AI_PROPOSED/VERIFIED to TRIAGED/ACCEPTED/REJECTED)."""
    stmt = select(Finding).where(
        Finding.id == finding_id,
        Finding.project_id == project_id,
    )
    result = await db.execute(stmt)
    finding = result.scalar_one_or_none()
    if not finding:
        raise HTTPException(status_code=404, detail="Finding not found")

    from datetime import datetime, timezone
    finding.status = new_status
    finding.triaged_by = str(current_user.id)
    finding.triaged_at = datetime.now(timezone.utc)
    if triage_note:
        finding.triage_note = triage_note

    await db.commit()
    await db.refresh(finding)
    return finding


# ============================================================================
# Evidence
# ============================================================================

@router.post("/evidence", response_model=EvidenceRead, status_code=status.HTTP_201_CREATED)
async def create_evidence(
    project_id: str,
    data: EvidenceCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.EVIDENCE_CREATE))],
) -> Evidence:
    """Add evidence to a finding."""
    # Verify finding belongs to project
    stmt = select(Finding).where(
        Finding.id == data.finding_id,
        Finding.project_id == project_id,
    )
    result = await db.execute(stmt)
    finding = result.scalar_one_or_none()
    if not finding:
        raise HTTPException(status_code=404, detail="Finding not found")

    evidence = Evidence(
        org_id=finding.org_id,
        finding_id=data.finding_id,
        type=data.type,
        content=data.content,
        url=data.url,
        mime_type=data.mime_type,
        size_bytes=data.size_bytes,
        description=data.description,
        sort_order=data.sort_order,
        uploaded_by=str(current_user.id),
    )
    db.add(evidence)
    await db.commit()
    await db.refresh(evidence)
    return evidence


@router.get("/evidence/{evidence_id}", response_model=EvidenceRead)
async def get_evidence(
    project_id: str,
    evidence_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.EVIDENCE_READ))],
) -> Evidence:
    """Get evidence by ID."""
    stmt = select(Evidence).where(
        Evidence.id == evidence_id,
    )
    result = await db.execute(stmt)
    evidence = result.scalar_one_or_none()
    if not evidence:
        raise HTTPException(status_code=404, detail="Evidence not found")

    # Verify finding belongs to project
    if evidence.finding:
        stmt = select(Finding).where(
            Finding.id == evidence.finding_id,
            Finding.project_id == project_id,
        )
        result = await db.execute(stmt)
        if not result.scalar_one_or_none():
            raise HTTPException(status_code=404, detail="Evidence not found")
    return evidence


@router.patch("/evidence/{evidence_id}", response_model=EvidenceRead)
async def update_evidence(
    project_id: str,
    evidence_id: str,
    data: EvidenceUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.EVIDENCE_UPDATE))],
) -> Evidence:
    """Update evidence (including redaction)."""
    stmt = select(Evidence).where(
        Evidence.id == evidence_id,
    )
    result = await db.execute(stmt)
    evidence = result.scalar_one_or_none()
    if not evidence:
        raise HTTPException(status_code=404, detail="Evidence not found")

    # Verify finding belongs to project
    if evidence.finding_id:
        stmt = select(Finding).where(
            Finding.id == evidence.finding_id,
            Finding.project_id == project_id,
        )
        result = await db.execute(stmt)
        if not result.scalar_one_or_none():
            raise HTTPException(status_code=404, detail="Evidence not found")

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(evidence, field, value)

    await db.commit()
    await db.refresh(evidence)
    return evidence


@router.delete("/evidence/{evidence_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_evidence(
    project_id: str,
    evidence_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.EVIDENCE_DELETE))],
) -> None:
    """Delete evidence."""
    stmt = select(Evidence).where(
        Evidence.id == evidence_id,
    )
    result = await db.execute(stmt)
    evidence = result.scalar_one_or_none()
    if not evidence:
        raise HTTPException(status_code=404, detail="Evidence not found")

    # Verify finding belongs to project
    if evidence.finding_id:
        stmt = select(Finding).where(
            Finding.id == evidence.finding_id,
            Finding.project_id == project_id,
        )
        result = await db.execute(stmt)
        if not result.scalar_one_or_none():
            raise HTTPException(status_code=404, detail="Evidence not found")

    await db.delete(evidence)
    await db.commit()


# ============================================================================
# Reports
# ============================================================================

@router.post("/reports", response_model=ReportRead, status_code=status.HTTP_201_CREATED)
async def create_report(
    project_id: str,
    data: ReportCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.REPORT_CREATE))],
) -> Report:
    """Create a new report."""
    org_id = await get_org_id_for_project(db, project_id)

    # Verify assessment belongs to project
    stmt = select(Assessment).where(
        Assessment.id == data.assessment_id,
        Assessment.project_id == project_id,
    )
    result = await db.execute(stmt)
    assessment = result.scalar_one_or_none()
    if not assessment:
        raise HTTPException(status_code=404, detail="Assessment not found")

    # Verify findings belong to assessment
    found = []
    if data.included_finding_ids:
        stmt = select(Finding).where(
            Finding.id.in_(data.included_finding_ids),
            Finding.assessment_id == data.assessment_id,
        )
        result = await db.execute(stmt)
        found = result.scalars().all()
        if len(found) != len(data.included_finding_ids):
            raise HTTPException(status_code=400, detail="Some findings do not belong to this assessment")

    # Calculate summary stats
    findings_by_severity: dict[str, int] = {}
    findings_by_status: dict[str, int] = {}
    for f in found:
        findings_by_severity[f.severity.value] = findings_by_severity.get(f.severity.value, 0) + 1
        findings_by_status[f.status.value] = findings_by_status.get(f.status.value, 0) + 1

    # Get next version number
    stmt = select(func.max(Report.version)).where(Report.assessment_id == data.assessment_id)
    result = await db.execute(stmt)
    max_version = result.scalar() or 0

    report = Report(
        org_id=org_id,
        project_id=project_id,
        assessment_id=data.assessment_id,
        title=data.title,
        version=max_version + 1,
        format=data.format,
        content_md=data.content_md,
        content_html=data.content_html,
        included_finding_ids=data.included_finding_ids,
        findings_by_severity=findings_by_severity,
        findings_by_status=findings_by_status,
        generated_by=str(current_user.id),
        generation_metadata=data.generation_metadata,
        status=ReportStatus.DRAFT,
    )
    db.add(report)
    await db.commit()
    await db.refresh(report)
    return report


@router.get("/reports", response_model=PaginatedResponse[ReportRead])
async def list_reports(
    project_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.REPORT_READ))],
    assessment_id: str | None = Query(None),
    status: ReportStatus | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> dict[str, Any]:
    """List reports for the project."""
    stmt = select(Report).where(Report.project_id == project_id)
    if assessment_id:
        stmt = stmt.where(Report.assessment_id == assessment_id)
    if status:
        stmt = stmt.where(Report.status == status)

    stmt = stmt.order_by(desc(Report.created_at))
    return await paginate(db, stmt, page, page_size, ReportRead)


@router.get("/reports/{report_id}", response_model=ReportRead)
async def get_report(
    project_id: str,
    report_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.REPORT_READ))],
) -> Report:
    """Get a report by ID."""
    stmt = select(Report).where(
        Report.id == report_id,
        Report.project_id == project_id,
    )
    result = await db.execute(stmt)
    report = result.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    return report


@router.patch("/reports/{report_id}", response_model=ReportRead)
async def update_report(
    project_id: str,
    report_id: str,
    data: ReportUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.REPORT_UPDATE))],
) -> Report:
    """Update a report."""
    stmt = select(Report).where(
        Report.id == report_id,
        Report.project_id == project_id,
    )
    result = await db.execute(stmt)
    report = result.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(report, field, value)

    await db.commit()
    await db.refresh(report)
    return report


@router.post("/reports/{report_id}/submit-review", response_model=ReportRead)
async def submit_report_for_review(
    project_id: str,
    report_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.REPORT_UPDATE))],
) -> Report:
    """Submit report for review."""
    stmt = select(Report).where(
        Report.id == report_id,
        Report.project_id == project_id,
    )
    result = await db.execute(stmt)
    report = result.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")

    if report.status != ReportStatus.DRAFT:
        raise HTTPException(status_code=400, detail="Report is not in draft state")

    from datetime import datetime, timezone
    report.status = ReportStatus.REVIEW

    await db.commit()
    await db.refresh(report)
    return report


@router.post("/reports/{report_id}/approve", response_model=ReportRead)
async def approve_report(
    project_id: str,
    report_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.REPORT_APPROVE))],
) -> Report:
    """Approve a report."""
    stmt = select(Report).where(
        Report.id == report_id,
        Report.project_id == project_id,
    )
    result = await db.execute(stmt)
    report = result.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")

    if report.status != ReportStatus.REVIEW:
        raise HTTPException(status_code=400, detail="Report is not in review state")

    from datetime import datetime, timezone
    report.status = ReportStatus.APPROVED
    report.approved_by = str(current_user.id)
    report.approved_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(report)
    return report


@router.post("/reports/{report_id}/release", response_model=ReportRead)
async def release_report(
    project_id: str,
    report_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.REPORT_RELEASE))],
) -> Report:
    """Release a report."""
    stmt = select(Report).where(
        Report.id == report_id,
        Report.project_id == project_id,
    )
    result = await db.execute(stmt)
    report = result.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")

    if report.status != ReportStatus.APPROVED:
        raise HTTPException(status_code=400, detail="Report is not approved")

    from datetime import datetime, timezone
    report.status = ReportStatus.RELEASED
    report.released_by = str(current_user.id)
    report.released_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(report)
    return report


@router.delete("/reports/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_report(
    project_id: str,
    report_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.REPORT_DELETE))],
) -> None:
    """Delete a report."""
    stmt = select(Report).where(
        Report.id == report_id,
        Report.project_id == project_id,
    )
    result = await db.execute(stmt)
    report = result.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")

    await db.delete(report)
    await db.commit()


# ============================================================================
# Analyzer Plugins (Org-scoped)
# ============================================================================

@router.post("/analyzers", response_model=AnalyzerPluginRead, status_code=status.HTTP_201_CREATED)
async def create_analyzer_plugin(
    data: AnalyzerPluginCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.ANALYZER_CREATE))],
) -> AnalyzerPlugin:
    """Create a new analyzer plugin."""
    from regis.db.models import Membership
    result = await db.execute(select(Membership.org_id).where(Membership.user_id == current_user.id).limit(1))
    org_id = result.scalar_one_or_none()
    if not org_id:
        raise HTTPException(status_code=400, detail="User not a member of any organization")

    plugin = AnalyzerPlugin(
        org_id=org_id,
        name=data.name,
        description=data.description,
        kind=data.kind,
        entry_point=data.entry_point,
        config_schema=data.config_schema,
        default_config=data.default_config,
        required_skills=data.required_skills,
        supported_languages=data.supported_languages,
        version=data.version,
    )
    db.add(plugin)
    await db.commit()
    await db.refresh(plugin)
    return plugin


@router.get("/analyzers", response_model=list[AnalyzerPluginRead])
async def list_analyzer_plugins(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.ANALYZER_READ))],
    kind: AssessmentKind | None = Query(None),
    is_active: bool | None = Query(None),
) -> list[AnalyzerPlugin]:
    """List analyzer plugins for the organization."""
    from regis.db.models import Membership
    result = await db.execute(select(Membership.org_id).where(Membership.user_id == current_user.id).limit(1))
    org_id = result.scalar_one_or_none()
    if not org_id:
        raise HTTPException(status_code=400, detail="User not a member of any organization")

    stmt = select(AnalyzerPlugin).where(AnalyzerPlugin.org_id == org_id)
    if kind:
        stmt = stmt.where(AnalyzerPlugin.kind == kind)
    if is_active is not None:
        stmt = stmt.where(AnalyzerPlugin.is_active == is_active)
    stmt = stmt.order_by(desc(AnalyzerPlugin.created_at))
    result = await db.execute(stmt)
    return list(result.scalars().all())


@router.get("/analyzers/{plugin_id}", response_model=AnalyzerPluginRead)
async def get_analyzer_plugin(
    plugin_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.ANALYZER_READ))],
) -> AnalyzerPlugin:
    """Get an analyzer plugin by ID."""
    from regis.db.models import Membership
    result = await db.execute(select(Membership.org_id).where(Membership.user_id == current_user.id).limit(1))
    org_id = result.scalar_one_or_none()
    if not org_id:
        raise HTTPException(status_code=400, detail="User not a member of any organization")

    stmt = select(AnalyzerPlugin).where(
        AnalyzerPlugin.id == plugin_id,
        AnalyzerPlugin.org_id == org_id,
    )
    result = await db.execute(stmt)
    plugin = result.scalar_one_or_none()
    if not plugin:
        raise HTTPException(status_code=404, detail="Analyzer plugin not found")
    return plugin


@router.patch("/analyzers/{plugin_id}", response_model=AnalyzerPluginRead)
async def update_analyzer_plugin(
    plugin_id: str,
    data: AnalyzerPluginUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.ANALYZER_UPDATE))],
) -> AnalyzerPlugin:
    """Update an analyzer plugin."""
    from regis.db.models import Membership
    result = await db.execute(select(Membership.org_id).where(Membership.user_id == current_user.id).limit(1))
    org_id = result.scalar_one_or_none()
    if not org_id:
        raise HTTPException(status_code=400, detail="User not a member of any organization")

    stmt = select(AnalyzerPlugin).where(
        AnalyzerPlugin.id == plugin_id,
        AnalyzerPlugin.org_id == org_id,
    )
    result = await db.execute(stmt)
    plugin = result.scalar_one_or_none()
    if not plugin:
        raise HTTPException(status_code=404, detail="Analyzer plugin not found")

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(plugin, field, value)

    await db.commit()
    await db.refresh(plugin)
    return plugin


@router.delete("/analyzers/{plugin_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_analyzer_plugin(
    plugin_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.ANALYZER_DELETE))],
) -> None:
    """Delete an analyzer plugin."""
    from regis.db.models import Membership
    result = await db.execute(select(Membership.org_id).where(Membership.user_id == current_user.id).limit(1))
    org_id = result.scalar_one_or_none()
    if not org_id:
        raise HTTPException(status_code=400, detail="User not a member of any organization")

    stmt = select(AnalyzerPlugin).where(
        AnalyzerPlugin.id == plugin_id,
        AnalyzerPlugin.org_id == org_id,
    )
    result = await db.execute(stmt)
    plugin = result.scalar_one_or_none()
    if not plugin:
        raise HTTPException(status_code=404, detail="Analyzer plugin not found")

    await db.delete(plugin)
    await db.commit()


# ============================================================================
# Report Sections
# ============================================================================


class ReportSectionCreate(BaseModel):
    version_no: int = Field(ge=1)
    position: int = Field(ge=0)
    kind: ReportSectionKind
    body_markdown: str | None = None
    generated_by_kind: str = Field(..., pattern="^(human|agent)$")
    reviewed_by: str | None = None


class ReportSectionUpdate(BaseModel):
    body_markdown: str | None = None
    reviewed_by: str | None = None


class ReportSectionRead(BaseModel):
    id: str
    org_id: str
    report_id: str
    version_no: int
    position: int
    kind: ReportSectionKind
    body_markdown: str | None
    generated_by_kind: str
    reviewed_by: str | None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


@router.get("/reports/{report_id}/sections", response_model=PaginatedResponse[ReportSectionRead])
async def list_report_sections(
    report_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.REPORT_READ))],
    version_no: int | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> Any:
    """List report sections for a report."""
    from regis.db.models import Membership

    result = await db.execute(select(Membership.org_id).where(Membership.user_id == current_user.id).limit(1))
    org_id = result.scalar_one_or_none()
    if not org_id:
        raise HTTPException(status_code=400, detail="User not a member of any organization")

    # Verify report exists and belongs to org
    report_stmt = select(Report).where(Report.id == report_id, Report.org_id == org_id)
    report_result = await db.execute(report_stmt)
    if not report_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Report not found")

    stmt = select(ReportSection).where(ReportSection.report_id == report_id, ReportSection.org_id == org_id)
    if version_no is not None:
        stmt = stmt.where(ReportSection.version_no == version_no)
    stmt = stmt.order_by(ReportSection.version_no, ReportSection.position)

    return await paginate(db, stmt, page, page_size)


@router.post("/reports/{report_id}/sections", response_model=ReportSectionRead, status_code=status.HTTP_201_CREATED)
async def create_report_section(
    report_id: str,
    data: ReportSectionCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.REPORT_UPDATE))],
) -> Any:
    """Create a new report section."""
    from regis.db.models import Membership

    result = await db.execute(select(Membership.org_id).where(Membership.user_id == current_user.id).limit(1))
    org_id = result.scalar_one_or_none()
    if not org_id:
        raise HTTPException(status_code=400, detail="User not a member of any organization")

    # Verify report exists and belongs to org
    report_stmt = select(Report).where(Report.id == report_id, Report.org_id == org_id)
    report_result = await db.execute(report_stmt)
    if not report_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Report not found")

    # Check for duplicate position
    dup_stmt = select(ReportSection).where(
        ReportSection.report_id == report_id,
        ReportSection.version_no == data.version_no,
        ReportSection.position == data.position,
    )
    if await db.execute(dup_stmt).scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Section position already exists for this version")

    section = ReportSection(
        org_id=org_id,
        report_id=report_id,
        version_no=data.version_no,
        position=data.position,
        kind=data.kind,
        body_markdown=data.body_markdown,
        generated_by_kind=data.generated_by_kind,
        reviewed_by=data.reviewed_by,
    )
    db.add(section)
    await db.commit()
    await db.refresh(section)
    return section


@router.get("/reports/{report_id}/sections/{section_id}", response_model=ReportSectionRead)
async def get_report_section(
    report_id: str,
    section_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.REPORT_READ))],
) -> Any:
    """Get a report section by ID."""
    from regis.db.models import Membership

    result = await db.execute(select(Membership.org_id).where(Membership.user_id == current_user.id).limit(1))
    org_id = result.scalar_one_or_none()
    if not org_id:
        raise HTTPException(status_code=400, detail="User not a member of any organization")

    stmt = select(ReportSection).where(
        ReportSection.id == section_id,
        ReportSection.report_id == report_id,
        ReportSection.org_id == org_id,
    )
    section = await db.execute(stmt).scalar_one_or_none()
    if not section:
        raise HTTPException(status_code=404, detail="Report section not found")
    return section


@router.patch("/reports/{report_id}/sections/{section_id}", response_model=ReportSectionRead)
async def update_report_section(
    report_id: str,
    section_id: str,
    data: ReportSectionUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.REPORT_UPDATE))],
) -> Any:
    """Update a report section."""
    from regis.db.models import Membership

    result = await db.execute(select(Membership.org_id).where(Membership.user_id == current_user.id).limit(1))
    org_id = result.scalar_one_or_none()
    if not org_id:
        raise HTTPException(status_code=400, detail="User not a member of any organization")

    stmt = select(ReportSection).where(
        ReportSection.id == section_id,
        ReportSection.report_id == report_id,
        ReportSection.org_id == org_id,
    )
    section = await db.execute(stmt).scalar_one_or_none()
    if not section:
        raise HTTPException(status_code=404, detail="Report section not found")

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(section, field, value)

    await db.commit()
    await db.refresh(section)
    return section


@router.delete("/reports/{report_id}/sections/{section_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_report_section(
    report_id: str,
    section_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.REPORT_UPDATE))],
) -> None:
    """Delete a report section."""
    from regis.db.models import Membership

    result = await db.execute(select(Membership.org_id).where(Membership.user_id == current_user.id).limit(1))
    org_id = result.scalar_one_or_none()
    if not org_id:
        raise HTTPException(status_code=400, detail="User not a member of any organization")

    stmt = select(ReportSection).where(
        ReportSection.id == section_id,
        ReportSection.report_id == report_id,
        ReportSection.org_id == org_id,
    )
    section = await db.execute(stmt).scalar_one_or_none()
    if not section:
        raise HTTPException(status_code=404, detail="Report section not found")

    await db.delete(section)
    await db.commit()


# ============================================================================
# Finding Versions
# ============================================================================


class FindingVersionRead(BaseModel):
    id: str
    finding_id: str
    version_no: int
    changed_by_kind: str
    changed_by_id: str
    change_type: str
    diff: dict
    note: str | None
    ts: datetime

    class Config:
        from_attributes = True


@router.get("/findings/{finding_id}/versions", response_model=PaginatedResponse[FindingVersionRead])
async def list_finding_versions(
    finding_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.FINDING_READ))],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> Any:
    """List version history for a finding."""
    from regis.db.models import Membership

    result = await db.execute(select(Membership.org_id).where(Membership.user_id == current_user.id).limit(1))
    org_id = result.scalar_one_or_none()
    if not org_id:
        raise HTTPException(status_code=400, detail="User not a member of any organization")

    # Verify finding exists and belongs to org
    finding_stmt = select(Finding).where(Finding.id == finding_id, Finding.org_id == org_id)
    if not await db.execute(finding_stmt).scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Finding not found")

    stmt = select(FindingVersion).where(FindingVersion.finding_id == finding_id).order_by(FindingVersion.version_no)
    return await paginate(db, stmt, page, page_size)


@router.get("/findings/{finding_id}/versions/{version_id}", response_model=FindingVersionRead)
async def get_finding_version(
    finding_id: str,
    version_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.FINDING_READ))],
) -> Any:
    """Get a specific finding version."""
    from regis.db.models import Membership

    result = await db.execute(select(Membership.org_id).where(Membership.user_id == current_user.id).limit(1))
    org_id = result.scalar_one_or_none()
    if not org_id:
        raise HTTPException(status_code=400, detail="User not a member of any organization")

    stmt = select(FindingVersion).where(
        FindingVersion.id == version_id,
        FindingVersion.finding_id == finding_id,
    )
    version = await db.execute(stmt).scalar_one_or_none()
    if not version:
        raise HTTPException(status_code=404, detail="Finding version not found")
    return version


# ============================================================================
# Finding References
# ============================================================================


class FindingReferenceCreate(BaseModel):
    ref_kind: ReferenceKind
    ref_id: str = Field(..., max_length=100)
    concept_id: str | None = None
    verified: bool = False


class FindingReferenceRead(BaseModel):
    id: str
    finding_id: str
    ref_kind: ReferenceKind
    ref_id: str
    concept_id: str | None
    verified: bool
    created_at: datetime

    class Config:
        from_attributes = True


@router.get("/findings/{finding_id}/references", response_model=PaginatedResponse[FindingReferenceRead])
async def list_finding_references(
    finding_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.FINDING_READ))],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> Any:
    """List references for a finding."""
    from regis.db.models import Membership

    result = await db.execute(select(Membership.org_id).where(Membership.user_id == current_user.id).limit(1))
    org_id = result.scalar_one_or_none()
    if not org_id:
        raise HTTPException(status_code=400, detail="User not a member of any organization")

    finding_stmt = select(Finding).where(Finding.id == finding_id, Finding.org_id == org_id)
    if not await db.execute(finding_stmt).scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Finding not found")

    stmt = select(FindingReference).where(FindingReference.finding_id == finding_id)
    return await paginate(db, stmt, page, page_size)


@router.post("/findings/{finding_id}/references", response_model=FindingReferenceRead, status_code=status.HTTP_201_CREATED)
async def create_finding_reference(
    finding_id: str,
    data: FindingReferenceCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.FINDING_UPDATE))],
) -> Any:
    """Add a reference to a finding."""
    from regis.db.models import Membership

    result = await db.execute(select(Membership.org_id).where(Membership.user_id == current_user.id).limit(1))
    org_id = result.scalar_one_or_none()
    if not org_id:
        raise HTTPException(status_code=400, detail="User not a member of any organization")

    finding_stmt = select(Finding).where(Finding.id == finding_id, Finding.org_id == org_id)
    if not await db.execute(finding_stmt).scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Finding not found")

    # Check for duplicate
    dup_stmt = select(FindingReference).where(
        FindingReference.finding_id == finding_id,
        FindingReference.ref_kind == data.ref_kind,
        FindingReference.ref_id == data.ref_id,
    )
    if await db.execute(dup_stmt).scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Reference already exists for this finding")

    ref = FindingReference(
        finding_id=finding_id,
        ref_kind=data.ref_kind,
        ref_id=data.ref_id,
        concept_id=data.concept_id,
        verified=data.verified,
    )
    db.add(ref)
    await db.commit()
    await db.refresh(ref)
    return ref


@router.delete("/findings/{finding_id}/references/{ref_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_finding_reference(
    finding_id: str,
    ref_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.FINDING_UPDATE))],
) -> None:
    """Delete a finding reference."""
    from regis.db.models import Membership

    result = await db.execute(select(Membership.org_id).where(Membership.user_id == current_user.id).limit(1))
    org_id = result.scalar_one_or_none()
    if not org_id:
        raise HTTPException(status_code=400, detail="User not a member of any organization")

    stmt = select(FindingReference).where(
        FindingReference.id == ref_id,
        FindingReference.finding_id == finding_id,
    )
    ref = await db.execute(stmt).scalar_one_or_none()
    if not ref:
        raise HTTPException(status_code=404, detail="Finding reference not found")

    await db.delete(ref)
    await db.commit()


# ============================================================================
# Finding Links
# ============================================================================


class FindingLinkCreate(BaseModel):
    related_finding_id: str
    link_type: FindingLinkType
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)


class FindingLinkRead(BaseModel):
    id: str
    finding_id: str
    related_finding_id: str
    link_type: FindingLinkType
    created_by: str
    confidence: float
    created_at: datetime

    class Config:
        from_attributes = True


@router.get("/findings/{finding_id}/links", response_model=PaginatedResponse[FindingLinkRead])
async def list_finding_links(
    finding_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.FINDING_READ))],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> Any:
    """List links for a finding."""
    from regis.db.models import Membership

    result = await db.execute(select(Membership.org_id).where(Membership.user_id == current_user.id).limit(1))
    org_id = result.scalar_one_or_none()
    if not org_id:
        raise HTTPException(status_code=400, detail="User not a member of any organization")

    finding_stmt = select(Finding).where(Finding.id == finding_id, Finding.org_id == org_id)
    if not await db.execute(finding_stmt).scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Finding not found")

    stmt = select(FindingLink).where(FindingLink.finding_id == finding_id)
    return await paginate(db, stmt, page, page_size)


@router.post("/findings/{finding_id}/links", response_model=FindingLinkRead, status_code=status.HTTP_201_CREATED)
async def create_finding_link(
    finding_id: str,
    data: FindingLinkCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.FINDING_UPDATE))],
) -> Any:
    """Create a link between findings."""
    from regis.db.models import Membership

    result = await db.execute(select(Membership.org_id).where(Membership.user_id == current_user.id).limit(1))
    org_id = result.scalar_one_or_none()
    if not org_id:
        raise HTTPException(status_code=400, detail="User not a member of any organization")

    finding_stmt = select(Finding).where(Finding.id == finding_id, Finding.org_id == org_id)
    if not await db.execute(finding_stmt).scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Finding not found")

    related_stmt = select(Finding).where(Finding.id == data.related_finding_id, Finding.org_id == org_id)
    if not await db.execute(related_stmt).scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Related finding not found")

    # Check for duplicate
    dup_stmt = select(FindingLink).where(
        FindingLink.finding_id == finding_id,
        FindingLink.related_finding_id == data.related_finding_id,
        FindingLink.link_type == data.link_type,
    )
    if await db.execute(dup_stmt).scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Link already exists")

    link = FindingLink(
        finding_id=finding_id,
        related_finding_id=data.related_finding_id,
        link_type=data.link_type,
        created_by=current_user.id,
        confidence=data.confidence,
    )
    db.add(link)
    await db.commit()
    await db.refresh(link)
    return link


@router.delete("/findings/{finding_id}/links/{link_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_finding_link(
    finding_id: str,
    link_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.FINDING_UPDATE))],
) -> None:
    """Delete a finding link."""
    from regis.db.models import Membership

    result = await db.execute(select(Membership.org_id).where(Membership.user_id == current_user.id).limit(1))
    org_id = result.scalar_one_or_none()
    if not org_id:
        raise HTTPException(status_code=400, detail="User not a member of any organization")

    stmt = select(FindingLink).where(
        FindingLink.id == link_id,
        FindingLink.finding_id == finding_id,
    )
    link = await db.execute(stmt).scalar_one_or_none()
    if not link:
        raise HTTPException(status_code=404, detail="Finding link not found")

    await db.delete(link)
    await db.commit()


# ============================================================================
# Vulnerability References
# ============================================================================


class VulnerabilityReferenceCreate(BaseModel):
    kind: ReferenceKind
    external_id: str = Field(..., max_length=100)
    title: str = Field(..., max_length=500)
    summary_short: str | None = None
    published_at: datetime | None = None
    modified_at: datetime | None = None
    cvss_records: list[dict] = Field(default_factory=list)
    affected: list[dict] = Field(default_factory=list)
    status: VulnRefStatus = VulnRefStatus.ACTIVE
    source_id: str | None = None
    last_verified_at: datetime | None = None
    concept_id: str | None = None


class VulnerabilityReferenceUpdate(BaseModel):
    title: str | None = Field(None, max_length=500)
    summary_short: str | None = None
    modified_at: datetime | None = None
    cvss_records: list[dict] | None = None
    affected: list[dict] | None = None
    status: VulnRefStatus | None = None
    last_verified_at: datetime | None = None
    concept_id: str | None = None


class VulnerabilityReferenceRead(BaseModel):
    id: str
    org_id: str
    kind: ReferenceKind
    external_id: str
    title: str
    summary_short: str | None
    published_at: datetime | None
    modified_at: datetime | None
    cvss_records: list[dict]
    affected: list[dict]
    status: VulnRefStatus
    source_id: str | None
    last_verified_at: datetime | None
    concept_id: str | None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


@router.get("/vulnerability-references", response_model=PaginatedResponse[VulnerabilityReferenceRead])
async def list_vulnerability_references(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.FINDING_READ))],
    kind: ReferenceKind | None = Query(None),
    status: VulnRefStatus | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> Any:
    """List vulnerability references for the organization."""
    from regis.db.models import Membership

    result = await db.execute(select(Membership.org_id).where(Membership.user_id == current_user.id).limit(1))
    org_id = result.scalar_one_or_none()
    if not org_id:
        raise HTTPException(status_code=400, detail="User not a member of any organization")

    stmt = select(VulnerabilityReference).where(VulnerabilityReference.org_id == org_id)
    if kind:
        stmt = stmt.where(VulnerabilityReference.kind == kind)
    if status:
        stmt = stmt.where(VulnerabilityReference.status == status)
    stmt = stmt.order_by(VulnerabilityReference.kind, VulnerabilityReference.external_id)

    return await paginate(db, stmt, page, page_size)


@router.post("/vulnerability-references", response_model=VulnerabilityReferenceRead, status_code=status.HTTP_201_CREATED)
async def create_vulnerability_reference(
    data: VulnerabilityReferenceCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.FINDING_UPDATE))],
) -> Any:
    """Create a vulnerability reference."""
    from regis.db.models import Membership

    result = await db.execute(select(Membership.org_id).where(Membership.user_id == current_user.id).limit(1))
    org_id = result.scalar_one_or_none()
    if not org_id:
        raise HTTPException(status_code=400, detail="User not a member of any organization")

    # Check for duplicate
    dup_stmt = select(VulnerabilityReference).where(
        VulnerabilityReference.org_id == org_id,
        VulnerabilityReference.kind == data.kind,
        VulnerabilityReference.external_id == data.external_id,
    )
    if await db.execute(dup_stmt).scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Vulnerability reference already exists")

    ref = VulnerabilityReference(
        org_id=org_id,
        kind=data.kind,
        external_id=data.external_id,
        title=data.title,
        summary_short=data.summary_short,
        published_at=data.published_at,
        modified_at=data.modified_at,
        cvss_records=data.cvss_records,
        affected=data.affected,
        status=data.status,
        source_id=data.source_id,
        last_verified_at=data.last_verified_at,
        concept_id=data.concept_id,
    )
    db.add(ref)
    await db.commit()
    await db.refresh(ref)
    return ref


@router.get("/vulnerability-references/{ref_id}", response_model=VulnerabilityReferenceRead)
async def get_vulnerability_reference(
    ref_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.FINDING_READ))],
) -> Any:
    """Get a vulnerability reference by ID."""
    from regis.db.models import Membership

    result = await db.execute(select(Membership.org_id).where(Membership.user_id == current_user.id).limit(1))
    org_id = result.scalar_one_or_none()
    if not org_id:
        raise HTTPException(status_code=400, detail="User not a member of any organization")

    stmt = select(VulnerabilityReference).where(
        VulnerabilityReference.id == ref_id,
        VulnerabilityReference.org_id == org_id,
    )
    ref = await db.execute(stmt).scalar_one_or_none()
    if not ref:
        raise HTTPException(status_code=404, detail="Vulnerability reference not found")
    return ref


@router.patch("/vulnerability-references/{ref_id}", response_model=VulnerabilityReferenceRead)
async def update_vulnerability_reference(
    ref_id: str,
    data: VulnerabilityReferenceUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.FINDING_UPDATE))],
) -> Any:
    """Update a vulnerability reference."""
    from regis.db.models import Membership

    result = await db.execute(select(Membership.org_id).where(Membership.user_id == current_user.id).limit(1))
    org_id = result.scalar_one_or_none()
    if not org_id:
        raise HTTPException(status_code=400, detail="User not a member of any organization")

    stmt = select(VulnerabilityReference).where(
        VulnerabilityReference.id == ref_id,
        VulnerabilityReference.org_id == org_id,
    )
    ref = await db.execute(stmt).scalar_one_or_none()
    if not ref:
        raise HTTPException(status_code=404, detail="Vulnerability reference not found")

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(ref, field, value)

    await db.commit()
    await db.refresh(ref)
    return ref


@router.delete("/vulnerability-references/{ref_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_vulnerability_reference(
    ref_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.FINDING_UPDATE))],
) -> None:
    """Delete a vulnerability reference."""
    from regis.db.models import Membership

    result = await db.execute(select(Membership.org_id).where(Membership.user_id == current_user.id).limit(1))
    org_id = result.scalar_one_or_none()
    if not org_id:
        raise HTTPException(status_code=400, detail="User not a member of any organization")

    stmt = select(VulnerabilityReference).where(
        VulnerabilityReference.id == ref_id,
        VulnerabilityReference.org_id == org_id,
    )
    ref = await db.execute(stmt).scalar_one_or_none()
    if not ref:
        raise HTTPException(status_code=404, detail="Vulnerability reference not found")

    await db.delete(ref)
    await db.commit()


# ============================================================================
# Finding Task Links
# ============================================================================


class FindingTaskLinkRead(BaseModel):
    id: str
    finding_id: str
    task_run_id: str | None
    node_id: str | None
    attempt_id: str | None
    created_at: datetime

    class Config:
        from_attributes = True


@router.get("/findings/{finding_id}/task-links", response_model=PaginatedResponse[FindingTaskLinkRead])
async def list_finding_task_links(
    finding_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.FINDING_READ))],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> Any:
    """List task links for a finding."""
    from regis.db.models import Membership

    result = await db.execute(select(Membership.org_id).where(Membership.user_id == current_user.id).limit(1))
    org_id = result.scalar_one_or_none()
    if not org_id:
        raise HTTPException(status_code=400, detail="User not a member of any organization")

    finding_stmt = select(Finding).where(Finding.id == finding_id, Finding.org_id == org_id)
    if not await db.execute(finding_stmt).scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Finding not found")

    stmt = select(FindingTaskLink).where(FindingTaskLink.finding_id == finding_id)
    return await paginate(db, stmt, page, page_size)


# ============================================================================
# Assessment Stage Logs
# ============================================================================


class AssessmentStageLogRead(BaseModel):
    id: str
    assessment_id: str
    from_stage: AssessmentStage | None
    to_stage: AssessmentStage
    actor_kind: str
    actor_id: str
    guard_results: dict
    ts: datetime

    class Config:
        from_attributes = True


@router.get("/assessments/{assessment_id}/stage-logs", response_model=PaginatedResponse[AssessmentStageLogRead])
async def list_assessment_stage_logs(
    assessment_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.ASSESSMENT_READ))],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> Any:
    """List stage transition logs for an assessment."""
    from regis.db.models import Membership

    result = await db.execute(select(Membership.org_id).where(Membership.user_id == current_user.id).limit(1))
    org_id = result.scalar_one_or_none()
    if not org_id:
        raise HTTPException(status_code=400, detail="User not a member of any organization")

    assessment_stmt = select(Assessment).where(Assessment.id == assessment_id, Assessment.org_id == org_id)
    if not await db.execute(assessment_stmt).scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Assessment not found")

    stmt = select(AssessmentStageLog).where(AssessmentStageLog.assessment_id == assessment_id).order_by(AssessmentStageLog.ts)
    return await paginate(db, stmt, page, page_size)
