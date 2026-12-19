from __future__ import annotations
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from regis.api.deps import get_current_user, get_db, verify_project_access
from regis.api.schemas import (
    PaginatedResponse,
    ProjectCreate,
    ProjectMemberCreate,
    ProjectMemberRead,
    ProjectMemberUpdate,
    ProjectRead,
    ProjectUpdate,
    UserRead,
)
from regis.core.ids import new_id
from regis.core.rbac import Permissions, require_permission, require_project_permission
from regis.db.models import Project, ProjectMember

router = APIRouter()

CurrentUser = Annotated[UserRead, Depends(get_current_user)]


@router.post(
    "",
    response_model=ProjectRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_project(project_data: ProjectCreate, db: Annotated[AsyncSession, Depends(get_db)], current_user: Annotated[UserRead, Depends(require_permission(Permissions.PROJECT_CREATE))]) -> ProjectRead:
    """Create a new project."""
    # Check if slug is unique
    result = await db.execute(select(Project).where(Project.slug == project_data.slug))
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Project slug already exists")

    project = Project(
        id=new_id(),
        name=project_data.name,
        slug=project_data.slug,
        description=project_data.description,
        budget_usd=project_data.budget_usd,
        budget_used_usd=0.0,
        settings=project_data.settings,
        owner_id=str(current_user.id),
        is_active=True,
    )
    db.add(project)
    await db.flush()

    # Add owner as project member
    member = ProjectMember(
        id=new_id(),
        project_id=project.id,
        user_id=str(current_user.id),
        role="owner",
        scopes={},
    )
    db.add(member)
    await db.commit()
    await db.refresh(project)

    return ProjectRead.model_validate(project)


@router.get(
    "",
    response_model=PaginatedResponse[ProjectRead],
)
async def list_projects(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(get_current_user)],
    page: int = 1,
    page_size: int = 20,
) -> PaginatedResponse[ProjectRead]:
    """List projects accessible to the current user."""
    from regis.core.pagination import paginate

    # Get projects where user is owner or member
    query = (
        select(Project)
        .join(ProjectMember, Project.id == ProjectMember.project_id, isouter=True)
        .where(
            (Project.owner_id == str(current_user.id)) | (ProjectMember.user_id == str(current_user.id))
        )
        .distinct()
        .order_by(Project.created_at.desc())
    )
    return await paginate(db, query, page, page_size, ProjectRead)


@router.get(
    "/{project_id}",
    response_model=ProjectRead,
)
async def get_project(
    project_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.PROJECT_READ))],
) -> ProjectRead:
    """Get project by ID."""
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    return ProjectRead.model_validate(project)


@router.patch(
    "/{project_id}",
    response_model=ProjectRead,
)
async def update_project(
    project_id: str,
    project_data: ProjectUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.PROJECT_UPDATE))],
) -> ProjectRead:
    """Update project (owner only)."""
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # Only owner can update
    if project.owner_id != str(current_user.id):
        raise HTTPException(status_code=403, detail="Only project owner can update")

    update_data = project_data.model_dump(exclude_unset=True)

    # Check slug uniqueness if being updated
    if "slug" in update_data:
        result = await db.execute(
            select(Project).where(Project.slug == update_data["slug"], Project.id != project_id)
        )
        if result.scalar_one_or_none():
            raise HTTPException(status_code=400, detail="Project slug already exists")

    for field, value in update_data.items():
        setattr(project, field, value)

    await db.commit()
    await db.refresh(project)

    return ProjectRead.model_validate(project)


@router.delete(
    "/{project_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_project(
    project_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.PROJECT_DELETE))],
) -> None:
    """Delete project (owner only)."""
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # Only owner can delete
    if project.owner_id != str(current_user.id):
        raise HTTPException(status_code=403, detail="Only project owner can delete")

    await db.delete(project)
    await db.commit()


# Project Members Endpoints


@router.post(
    "/{project_id}/members",
    response_model=ProjectMemberRead,
    status_code=status.HTTP_201_CREATED,
)
async def add_project_member(
    project_id: str,
    member_data: ProjectMemberCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.PROJECT_MANAGE_MEMBERS))],
) -> ProjectMemberRead:
    """Add a member to the project (owner only)."""
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # Only owner can add members
    if project.owner_id != str(current_user.id):
        raise HTTPException(status_code=403, detail="Only project owner can add members")

    # Check if user is already a member
    result = await db.execute(
        select(ProjectMember).where(
            ProjectMember.project_id == project_id,
            ProjectMember.user_id == member_data.user_id,
        )
    )
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="User is already a member of this project")

    member = ProjectMember(
        id=new_id(),
        project_id=project_id,
        user_id=member_data.user_id,
        role=member_data.role,
        scopes=member_data.scopes,
    )
    db.add(member)
    await db.commit()
    await db.refresh(member)

    return ProjectMemberRead.model_validate(member)


@router.get(
    "/{project_id}/members",
    response_model=PaginatedResponse[ProjectMemberRead],
)
async def list_project_members(
    project_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.PROJECT_READ))],
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    """List project members."""
    await verify_project_access(project_id, current_user, db)

    from regis.core.pagination import paginate

    query = (
        select(ProjectMember)
        .where(ProjectMember.project_id == project_id)
        .order_by(ProjectMember.created_at.desc())
    )
    return await paginate(db, query, page, page_size, ProjectMemberRead)


@router.get(
    "/{project_id}/members/{member_id}",
    response_model=ProjectMemberRead,
)
async def get_project_member(
    project_id: str,
    member_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.PROJECT_READ))],
) -> ProjectMemberRead:
    """Get a specific project member."""
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(
        select(ProjectMember).where(
            ProjectMember.id == member_id,
            ProjectMember.project_id == project_id,
        )
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")

    return ProjectMemberRead.model_validate(member)


@router.patch(
    "/{project_id}/members/{member_id}",
    response_model=ProjectMemberRead,
)
async def update_project_member(
    project_id: str,
    member_id: str,
    member_data: ProjectMemberUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.PROJECT_MANAGE_MEMBERS))],
) -> ProjectMemberRead:
    """Update a project member's role or scopes (owner only)."""
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # Only owner can update members
    if project.owner_id != str(current_user.id):
        raise HTTPException(status_code=403, detail="Only project owner can update members")

    result = await db.execute(
        select(ProjectMember).where(
            ProjectMember.id == member_id,
            ProjectMember.project_id == project_id,
        )
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")

    update_data = member_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(member, field, value)

    await db.commit()
    await db.refresh(member)

    return ProjectMemberRead.model_validate(member)


@router.delete(
    "/{project_id}/members/{member_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_project_member(
    project_id: str,
    member_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.PROJECT_MANAGE_MEMBERS))],
) -> None:
    """Remove a member from the project (owner only)."""
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # Only owner can remove members
    if project.owner_id != str(current_user.id):
        raise HTTPException(status_code=403, detail="Only project owner can remove members")

    result = await db.execute(
        select(ProjectMember).where(
            ProjectMember.id == member_id,
            ProjectMember.project_id == project_id,
        )
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")

    # Cannot remove owner
    if member.user_id == project.owner_id:
        raise HTTPException(status_code=400, detail="Cannot remove project owner")

    await db.delete(member)
    await db.commit()