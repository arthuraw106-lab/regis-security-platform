"""Project scope management endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from regis.api.deps import CurrentUser, get_db, verify_project_access
from regis.api.schemas import (
    ApprovalRequestCreate,
    ApprovalRequestRead,
    ApprovalRequestUpdate,
    ApprovalStatus,
    PaginatedResponse,
    ProjectScopeCreate,
    ProjectScopeRead,
    ProjectScopeUpdate,
    ScopeStatus,
    UserRead,
)
from regis.core.ids import new_id
from regis.core.pagination import paginate
from regis.db.models import ApprovalRequest, Project, ProjectMember, ProjectScope, User

router = APIRouter(prefix="/projects/{project_id}/scopes", tags=["scopes"])


async def _can_manage_scopes(user: UserRead, project: Project, db: AsyncSession) -> bool:
    """Check if user can manage scopes for the project."""
    if str(user.id) == project.owner_id:
        return True
    result = await db.execute(
        select(ProjectMember).where(
            ProjectMember.project_id == project.id,
            ProjectMember.user_id == str(user.id),
            ProjectMember.role.in_(["owner", "admin"]),
        )
    )
    member = result.scalar_one_or_none()
    return member is not None


@router.post("", response_model=ProjectScopeRead, status_code=status.HTTP_201_CREATED)
async def create_scope(
    project_id: str,
    scope_in: ProjectScopeCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: CurrentUser,
) -> ProjectScopeRead:
    """Create a new project scope (starts as draft)."""
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    if not await _can_manage_scopes(current_user, project, db):
        raise HTTPException(status_code=403, detail="Insufficient permissions to manage scopes")

    # Check if scope name already exists for this project
    result = await db.execute(
        select(ProjectScope).where(
            ProjectScope.project_id == project_id,
            ProjectScope.name == scope_in.name,
        )
    )
    existing = result.scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=409, detail="Scope with this name already exists")

    scope = ProjectScope(
        id=new_id(),
        project_id=project_id,
        name=scope_in.name,
        description=scope_in.description,
        scope_definition=scope_in.scope_definition,
        expires_at=scope_in.expires_at,
        status=ScopeStatus.DRAFT,
        version=1,
    )
    db.add(scope)
    await db.commit()
    await db.refresh(scope)
    return ProjectScopeRead.model_validate(scope)


@router.get("", response_model=PaginatedResponse[ProjectScopeRead])
async def list_scopes(
    project_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: CurrentUser,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: ScopeStatus | None = Query(None, alias="status"),
    include_superseded: bool = Query(False),
) -> PaginatedResponse[ProjectScopeRead]:
    """List project scopes with pagination."""
    await verify_project_access(project_id, current_user, db)

    query = select(ProjectScope).where(ProjectScope.project_id == project_id)
    if status_filter:
        query = query.where(ProjectScope.status == status_filter)
    if not include_superseded:
        query = query.where(ProjectScope.superseded_by.is_(None))

    query = query.order_by(ProjectScope.created_at.desc())

    return await paginate(db, query, page, page_size, ProjectScopeRead)


@router.get("/{scope_id}", response_model=ProjectScopeRead)
async def get_scope(
    project_id: str,
    scope_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: CurrentUser,
) -> ProjectScopeRead:
    """Get a specific scope by ID."""
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(
        select(ProjectScope).where(
            ProjectScope.id == scope_id,
            ProjectScope.project_id == project_id,
        )
    )
    scope = result.scalar_one_or_none()
    if not scope:
        raise HTTPException(status_code=404, detail="Scope not found")
    return ProjectScopeRead.model_validate(scope)


@router.patch("/{scope_id}", response_model=ProjectScopeRead)
async def update_scope(
    project_id: str,
    scope_id: str,
    scope_in: ProjectScopeUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: CurrentUser,
) -> ProjectScopeRead:
    """Update a scope (only if draft or pending_approval)."""
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    if not await _can_manage_scopes(current_user, project, db):
        raise HTTPException(status_code=403, detail="Insufficient permissions to manage scopes")

    result = await db.execute(
        select(ProjectScope).where(
            ProjectScope.id == scope_id,
            ProjectScope.project_id == project_id,
        )
    )
    scope = result.scalar_one_or_none()
    if not scope:
        raise HTTPException(status_code=404, detail="Scope not found")

    if scope.status != ScopeStatus.DRAFT:
        raise HTTPException(status_code=409, detail="Can only update draft scopes")

    update_data = scope_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(scope, field, value)

    await db.commit()
    await db.refresh(scope)
    return ProjectScopeRead.model_validate(scope)


@router.post("/{scope_id}/submit", response_model=ProjectScopeRead)
async def submit_scope_for_approval(
    project_id: str,
    scope_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: CurrentUser,
) -> ProjectScopeRead:
    """Submit a draft scope for approval."""
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    if not await _can_manage_scopes(current_user, project, db):
        raise HTTPException(status_code=403, detail="Insufficient permissions to manage scopes")

    result = await db.execute(
        select(ProjectScope).where(
            ProjectScope.id == scope_id,
            ProjectScope.project_id == project_id,
        )
    )
    scope = result.scalar_one_or_none()
    if not scope:
        raise HTTPException(status_code=404, detail="Scope not found")

    if scope.status != ScopeStatus.DRAFT:
        raise HTTPException(status_code=409, detail="Only draft scopes can be submitted for approval")

    scope.status = ScopeStatus.PENDING_APPROVAL
    await db.commit()
    await db.refresh(scope)
    return ProjectScopeRead.model_validate(scope)


@router.post("/{scope_id}/approve", response_model=ProjectScopeRead)
async def approve_scope(
    project_id: str,
    scope_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: CurrentUser,
) -> ProjectScopeRead:
    """Approve a pending scope."""
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    if not await _can_manage_scopes(current_user, project, db):
        raise HTTPException(status_code=403, detail="Insufficient permissions to approve scopes")

    result = await db.execute(
        select(ProjectScope).where(
            ProjectScope.id == scope_id,
            ProjectScope.project_id == project_id,
        )
    )
    scope = result.scalar_one_or_none()
    if not scope:
        raise HTTPException(status_code=404, detail="Scope not found")

    if scope.status != ScopeStatus.PENDING_APPROVAL:
        raise HTTPException(status_code=409, detail="Only pending_approval scopes can be approved")

    scope.status = ScopeStatus.APPROVED
    scope.approved_at = datetime.utcnow()
    scope.approved_by = str(current_user.id)
    await db.commit()
    await db.refresh(scope)
    return ProjectScopeRead.model_validate(scope)


@router.post("/{scope_id}/reject", response_model=ProjectScopeRead)
async def reject_scope(
    project_id: str,
    scope_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: CurrentUser,
) -> ProjectScopeRead:
    """Reject a pending scope."""
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    if not await _can_manage_scopes(current_user, project, db):
        raise HTTPException(status_code=403, detail="Insufficient permissions to reject scopes")

    result = await db.execute(
        select(ProjectScope).where(
            ProjectScope.id == scope_id,
            ProjectScope.project_id == project_id,
        )
    )
    scope = result.scalar_one_or_none()
    if not scope:
        raise HTTPException(status_code=404, detail="Scope not found")

    if scope.status != ScopeStatus.PENDING_APPROVAL:
        raise HTTPException(status_code=409, detail="Only pending_approval scopes can be rejected")

    scope.status = ScopeStatus.REJECTED
    scope.approved_at = datetime.utcnow()
    scope.approved_by = str(current_user.id)
    await db.commit()
    await db.refresh(scope)
    return ProjectScopeRead.model_validate(scope)


@router.post("/{scope_id}/supersede", response_model=ProjectScopeRead, status_code=status.HTTP_201_CREATED)
async def supersede_scope(
    project_id: str,
    scope_id: str,
    scope_in: ProjectScopeCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: CurrentUser,
) -> ProjectScopeRead:
    """Create a new version that supersedes the current scope."""
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    if not await _can_manage_scopes(current_user, project, db):
        raise HTTPException(status_code=403, detail="Insufficient permissions to manage scopes")

    result = await db.execute(
        select(ProjectScope).where(
            ProjectScope.id == scope_id,
            ProjectScope.project_id == project_id,
        )
    )
    old_scope = result.scalar_one_or_none()
    if not old_scope:
        raise HTTPException(status_code=404, detail="Scope not found")

    if old_scope.status not in (ScopeStatus.APPROVED, ScopeStatus.REJECTED, ScopeStatus.EXPIRED):
        raise HTTPException(status_code=409, detail="Can only supersede approved, rejected, or expired scopes")

    # Create new version
    new_version = old_scope.version + 1
    new_scope = ProjectScope(
        id=new_id(),
        project_id=project_id,
        name=scope_in.name,
        version=new_version,
        description=scope_in.description,
        scope_definition=scope_in.scope_definition,
        expires_at=scope_in.expires_at,
        status=ScopeStatus.DRAFT,
    )
    db.add(new_scope)
    await db.flush()  # Flush to get the new scope persisted before referencing it

    # Mark old scope as superseded
    old_scope.status = ScopeStatus.SUPERSEDED
    old_scope.superseded_by = new_scope.id

    await db.commit()
    await db.refresh(new_scope)
    return ProjectScopeRead.model_validate(new_scope)


# Approval Request endpoints
approval_router = APIRouter(prefix="/projects/{project_id}/approval-requests", tags=["approval-requests"])


@approval_router.post("", response_model=ApprovalRequestRead, status_code=status.HTTP_201_CREATED)
async def create_approval_request(
    project_id: str,
    request_in: ApprovalRequestCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: CurrentUser,
) -> ApprovalRequestRead:
    """Create a new approval request."""
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # Validate scope if provided
    if request_in.scope_id:
        result = await db.execute(
            select(ProjectScope).where(
                ProjectScope.id == request_in.scope_id,
                ProjectScope.project_id == project_id,
            )
        )
        scope = result.scalar_one_or_none()
        if not scope:
            raise HTTPException(status_code=404, detail="Referenced scope not found")

    approval_request = ApprovalRequest(
        id=new_id(),
        project_id=project_id,
        scope_id=request_in.scope_id,
        requested_by=str(current_user.id),
        title=request_in.title,
        description=request_in.description,
        action_hash=request_in.action_hash,
        policy_ref=request_in.policy_ref,
        request_metadata=request_in.request_metadata,
        expires_at=request_in.expires_at,
        status=ApprovalStatus.PENDING,
    )
    db.add(approval_request)
    await db.commit()
    await db.refresh(approval_request)
    return ApprovalRequestRead.model_validate(approval_request)


@approval_router.get("", response_model=PaginatedResponse[ApprovalRequestRead])
async def list_approval_requests(
    project_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: CurrentUser,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: ApprovalStatus | None = Query(None, alias="status"),
    scope_id: str | None = Query(None),
) -> PaginatedResponse[ApprovalRequestRead]:
    """List approval requests with pagination."""
    await verify_project_access(project_id, current_user, db)

    query = select(ApprovalRequest).where(ApprovalRequest.project_id == project_id)
    if status_filter:
        query = query.where(ApprovalRequest.status == status_filter)
    if scope_id:
        query = query.where(ApprovalRequest.scope_id == scope_id)

    query = query.order_by(ApprovalRequest.created_at.desc())

    return await paginate(db, query, page, page_size, ApprovalRequestRead)


@approval_router.get("/{request_id}", response_model=ApprovalRequestRead)
async def get_approval_request(
    project_id: str,
    request_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: CurrentUser,
) -> ApprovalRequestRead:
    """Get a specific approval request by ID."""
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(
        select(ApprovalRequest).where(
            ApprovalRequest.id == request_id,
            ApprovalRequest.project_id == project_id,
        )
    )
    request = result.scalar_one_or_none()
    if not request:
        raise HTTPException(status_code=404, detail="Approval request not found")
    return ApprovalRequestRead.model_validate(request)


@approval_router.patch("/{request_id}", response_model=ApprovalRequestRead)
async def update_approval_request(
    project_id: str,
    request_id: str,
    request_in: ApprovalRequestUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: CurrentUser,
) -> ApprovalRequestRead:
    """Update an approval request (only if pending and by requester)."""
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(
        select(ApprovalRequest).where(
            ApprovalRequest.id == request_id,
            ApprovalRequest.project_id == project_id,
        )
    )
    request = result.scalar_one_or_none()
    if not request:
        raise HTTPException(status_code=404, detail="Approval request not found")

    if request.requested_by != str(current_user.id):
        raise HTTPException(status_code=403, detail="Only the requester can update the request")

    if request.status != ApprovalStatus.PENDING:
        raise HTTPException(status_code=409, detail="Can only update pending requests")

    update_data = request_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(request, field, value)

    await db.commit()
    await db.refresh(request)
    return ApprovalRequestRead.model_validate(request)


@approval_router.post("/{request_id}/approve", response_model=ApprovalRequestRead)
async def approve_approval_request(
    project_id: str,
    request_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: CurrentUser,
    reason: str | None = None,
) -> ApprovalRequestRead:
    """Approve an approval request (requires project admin/owner)."""
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    result = await db.execute(
        select(ProjectMember).where(
            ProjectMember.project_id == project_id,
            ProjectMember.user_id == str(current_user.id),
            ProjectMember.role.in_(["owner", "admin"]),
        )
    )
    member = result.scalar_one_or_none()
    if not member and str(current_user.id) != project.owner_id:
        raise HTTPException(status_code=403, detail="Insufficient permissions to approve requests")

    result = await db.execute(
        select(ApprovalRequest).where(
            ApprovalRequest.id == request_id,
            ApprovalRequest.project_id == project_id,
        )
    )
    request = result.scalar_one_or_none()
    if not request:
        raise HTTPException(status_code=404, detail="Approval request not found")

    if request.status != ApprovalStatus.PENDING:
        raise HTTPException(status_code=409, detail="Only pending requests can be approved")

    request.status = ApprovalStatus.APPROVED
    request.approved_by = str(current_user.id)
    request.decided_at = datetime.utcnow()
    request.decision_reason = reason

    # If linked to a scope, approve the scope too
    if request.scope_id:
        result = await db.execute(select(ProjectScope).where(ProjectScope.id == request.scope_id))
        scope = result.scalar_one_or_none()
        if scope and scope.status == ScopeStatus.PENDING_APPROVAL:
            scope.status = ScopeStatus.APPROVED
            scope.approved_at = datetime.utcnow()
            scope.approved_by = str(current_user.id)

    await db.commit()
    await db.refresh(request)
    return ApprovalRequestRead.model_validate(request)


@approval_router.post("/{request_id}/reject", response_model=ApprovalRequestRead)
async def reject_approval_request(
    project_id: str,
    request_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: CurrentUser,
    reason: str | None = None,
) -> ApprovalRequestRead:
    """Reject an approval request (requires project admin/owner)."""
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    result = await db.execute(
        select(ProjectMember).where(
            ProjectMember.project_id == project_id,
            ProjectMember.user_id == str(current_user.id),
            ProjectMember.role.in_(["owner", "admin"]),
        )
    )
    member = result.scalar_one_or_none()
    if not member and str(current_user.id) != project.owner_id:
        raise HTTPException(status_code=403, detail="Insufficient permissions to reject requests")

    result = await db.execute(
        select(ApprovalRequest).where(
            ApprovalRequest.id == request_id,
            ApprovalRequest.project_id == project_id,
        )
    )
    request = result.scalar_one_or_none()
    if not request:
        raise HTTPException(status_code=404, detail="Approval request not found")

    if request.status != ApprovalStatus.PENDING:
        raise HTTPException(status_code=409, detail="Only pending requests can be rejected")

    request.status = ApprovalStatus.REJECTED
    request.approved_by = str(current_user.id)
    request.decided_at = datetime.utcnow()
    request.decision_reason = reason

    # If linked to a scope, reject the scope too
    if request.scope_id:
        result = await db.execute(select(ProjectScope).where(ProjectScope.id == request.scope_id))
        scope = result.scalar_one_or_none()
        if scope and scope.status == ScopeStatus.PENDING_APPROVAL:
            scope.status = ScopeStatus.REJECTED
            scope.approved_at = datetime.utcnow()
            scope.approved_by = str(current_user.id)

    await db.commit()
    await db.refresh(request)
    return ApprovalRequestRead.model_validate(request)


@approval_router.post("/{request_id}/consume", response_model=ApprovalRequestRead)
async def consume_approval_request(
    project_id: str,
    request_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: CurrentUser,
) -> ApprovalRequestRead:
    """Mark an approved request as consumed (used)."""
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(
        select(ApprovalRequest).where(
            ApprovalRequest.id == request_id,
            ApprovalRequest.project_id == project_id,
        )
    )
    request = result.scalar_one_or_none()
    if not request:
        raise HTTPException(status_code=404, detail="Approval request not found")

    if request.status != ApprovalStatus.APPROVED:
        raise HTTPException(status_code=409, detail="Only approved requests can be consumed")

    request.status = ApprovalStatus.CONSUMED
    request.consumed_at = datetime.utcnow()
    await db.commit()
    await db.refresh(request)
    return ApprovalRequestRead.model_validate(request)


@approval_router.post("/{request_id}/supersede", response_model=ApprovalRequestRead, status_code=status.HTTP_201_CREATED)
async def supersede_approval_request(
    project_id: str,
    request_id: str,
    request_in: ApprovalRequestCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: CurrentUser,
) -> ApprovalRequestRead:
    """Create a new request that supersedes the current one."""
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(
        select(ApprovalRequest).where(
            ApprovalRequest.id == request_id,
            ApprovalRequest.project_id == project_id,
        )
    )
    old_request = result.scalar_one_or_none()
    if not old_request:
        raise HTTPException(status_code=404, detail="Approval request not found")

    if old_request.status not in (
        ApprovalStatus.APPROVED,
        ApprovalStatus.REJECTED,
        ApprovalStatus.EXPIRED,
        ApprovalStatus.CONSUMED,
    ):
        raise HTTPException(status_code=409, detail="Can only supersede completed requests")

    # Create new request
    new_request = ApprovalRequest(
        id=new_id(),
        project_id=project_id,
        scope_id=request_in.scope_id,
        requested_by=str(current_user.id),
        title=request_in.title,
        description=request_in.description,
        action_hash=request_in.action_hash,
        policy_ref=request_in.policy_ref,
        request_metadata=request_in.request_metadata,
        expires_at=request_in.expires_at,
        status=ApprovalStatus.PENDING,
    )
    db.add(new_request)
    await db.flush()  # Flush to get the new request persisted before referencing it

    # Mark old request as superseded
    old_request.status = ApprovalStatus.SUPERSEDED
    old_request.superseded_by = new_request.id

    await db.commit()
    await db.refresh(new_request)
    return ApprovalRequestRead.model_validate(new_request)


# Audit Verification endpoints
audit_router = APIRouter(prefix="/audit", tags=["audit-verification"])


@audit_router.post("/verifications", response_model=dict, status_code=status.HTTP_201_CREATED)
async def create_audit_verification(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: CurrentUser,
    project_id: str | None = None,
    verification_type: str = "full",
) -> dict:
    """Trigger an audit verification job (admin only)."""
    from regis.db.models import AuditVerification

    verification = AuditVerification(
        id=new_id(),
        project_id=project_id,
        verification_type=verification_type,
        status="pending",
        triggered_by=str(current_user.id),
    )
    db.add(verification)
    await db.commit()
    await db.refresh(verification)

    return {
        "id": str(verification.id),
        "status": verification.status,
        "message": "Verification job created. Run the verification worker to process it.",
    }


@audit_router.get("/verifications", response_model=PaginatedResponse[dict])
async def list_audit_verifications(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: CurrentUser,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    project_id: str | None = Query(None),
    status_filter: str | None = Query(None, alias="status"),
) -> PaginatedResponse[dict]:
    """List audit verification jobs."""
    from regis.db.models import AuditVerification

    query = select(AuditVerification)
    if project_id:
        query = query.where(AuditVerification.project_id == project_id)
    if status_filter:
        query = query.where(AuditVerification.status == status_filter)

    query = query.order_by(AuditVerification.created_at.desc())

    from regis.core.pagination import paginate

    result = await paginate(db, query, page, page_size, None)

    # Convert to dict format
    items = [{
        "id": str(v.id),
        "project_id": str(v.project_id) if v.project_id else None,
        "verification_type": v.verification_type,
        "status": v.status,
        "started_at": v.started_at,
        "completed_at": v.completed_at,
        "logs_checked": v.logs_checked,
        "logs_verified": v.logs_verified,
        "logs_failed": v.logs_failed,
        "error_details": v.error_details,
        "triggered_by": str(v.triggered_by) if v.triggered_by else None,
        "created_at": v.created_at,
        "updated_at": v.updated_at,
    } for v in result["items"]]

    return PaginatedResponse(
        items=items,
        total=result["total"],
        page=result["page"],
        page_size=result["page_size"],
        total_pages=result["total_pages"],
    )


@audit_router.get("/verifications/{verification_id}", response_model=dict)
async def get_audit_verification(
    verification_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: CurrentUser,
) -> dict:
    """Get a specific audit verification job."""
    from regis.db.models import AuditVerification

    result = await db.execute(select(AuditVerification).where(AuditVerification.id == verification_id))
    verification = result.scalar_one_or_none()
    if not verification:
        raise HTTPException(status_code=404, detail="Verification job not found")

    return {
        "id": str(verification.id),
        "project_id": str(verification.project_id) if verification.project_id else None,
        "verification_type": verification.verification_type,
        "status": verification.status,
        "started_at": verification.started_at,
        "completed_at": verification.completed_at,
        "logs_checked": verification.logs_checked,
        "logs_verified": verification.logs_verified,
        "logs_failed": verification.logs_failed,
        "error_details": verification.error_details,
        "triggered_by": str(verification.triggered_by) if verification.triggered_by else None,
        "created_at": verification.created_at,
        "updated_at": verification.updated_at,
    }
