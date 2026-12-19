"""Organization API endpoints."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from regis.api.deps import get_current_user, get_db
from regis.api.schemas import (
    MembershipCreate,
    MembershipRead,
    MembershipUpdate,
    OrganizationCreate,
    OrganizationRead,
    OrganizationUpdate,
    PaginatedResponse,
    UserRead,
)
from regis.core.pagination import paginate
from regis.core.rbac import Permissions, require_permission
from regis.db.models import Membership, Organization

router = APIRouter(prefix="/organizations", tags=["organizations"])


async def verify_org_access(org_id: str, current_user: UserRead, db: AsyncSession) -> Organization:
    """Verify user has access to organization (owner or member)."""
    result = await db.execute(
        select(Organization).where(Organization.id == org_id)
    )
    org = result.scalar_one_or_none()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")

    # Check if user is owner (org creator) or member
    # For now, we consider the creator as owner. In a real app, you might have an owner_id field.
    # Check membership
    membership_result = await db.execute(
        select(Membership).where(
            Membership.org_id == org_id,
            Membership.user_id == str(current_user.id),
        )
    )
    membership = membership_result.scalar_one_or_none()

    # Allow access if user is a member (any role) or has admin permission
    # Note: Organization doesn't have an owner_id field currently, so we rely on membership
    if not membership:
        # Check if user has global admin permission
        from regis.core.rbac import get_user_permissions
        permissions = await get_user_permissions(db, str(current_user.id))
        if Permissions.ADMIN_ALL not in permissions:
            raise HTTPException(status_code=403, detail="Access denied")

    return org


@router.post(
    "",
    response_model=OrganizationRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_organization(
    org_data: OrganizationCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_permission(Permissions.ORG_CREATE))],
) -> OrganizationRead:
    """Create a new organization."""
    # Check slug uniqueness
    result = await db.execute(select(Organization).where(Organization.slug == org_data.slug))
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Organization slug already exists")

    org = Organization(
        name=org_data.name,
        slug=org_data.slug,
        settings=org_data.settings,
    )
    db.add(org)
    await db.flush()

    # Add creator as owner member
    membership = Membership(
        org_id=org.id,
        user_id=current_user.id,
        role="owner",
    )
    db.add(membership)

    await db.commit()
    await db.refresh(org)
    return OrganizationRead.model_validate(org)


@router.get(
    "",
    response_model=PaginatedResponse[OrganizationRead],
)
async def list_organizations(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(get_current_user)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> dict[str, Any]:
    """List organizations accessible to the current user."""
    # Get organizations where user is a member
    query = (
        select(Organization)
        .join(Membership, Organization.id == Membership.org_id)
        .where(Membership.user_id == str(current_user.id))
        .distinct()
        .order_by(Organization.created_at.desc())
    )
    return await paginate(db, query, page, page_size, OrganizationRead)


@router.get(
    "/{org_id}",
    response_model=OrganizationRead,
)
async def get_organization(
    org_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(get_current_user)],
) -> OrganizationRead:
    """Get organization by ID."""
    org = await verify_org_access(org_id, current_user, db)
    return OrganizationRead.model_validate(org)


@router.patch(
    "/{org_id}",
    response_model=OrganizationRead,
)
async def update_organization(
    org_id: str,
    org_data: OrganizationUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(get_current_user)],
) -> OrganizationRead:
    """Update organization (owner only)."""
    org = await verify_org_access(org_id, current_user, db)

    # Check if user is owner
    membership_result = await db.execute(
        select(Membership).where(
            Membership.org_id == org_id,
            Membership.user_id == str(current_user.id),
        )
    )
    membership = membership_result.scalar_one_or_none()

    if not membership or membership.role != "owner":
        raise HTTPException(status_code=403, detail="Only organization owner can update")

    # Check slug uniqueness if changing
    if org_data.slug and org_data.slug != org.slug:
        result = await db.execute(select(Organization).where(Organization.slug == org_data.slug))
        if result.scalar_one_or_none():
            raise HTTPException(status_code=400, detail="Organization slug already exists")

    update_data = org_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(org, field, value)

    await db.commit()
    await db.refresh(org)
    return OrganizationRead.model_validate(org)


@router.delete(
    "/{org_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_organization(
    org_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(get_current_user)],
) -> None:
    """Delete organization (owner only)."""
    org = await verify_org_access(org_id, current_user, db)

    # Check if user is owner
    membership_result = await db.execute(
        select(Membership).where(
            Membership.org_id == org_id,
            Membership.user_id == str(current_user.id),
        )
    )
    membership = membership_result.scalar_one_or_none()

    if not membership or membership.role != "owner":
        raise HTTPException(status_code=403, detail="Only organization owner can delete")

    await db.delete(org)
    await db.commit()


# Membership endpoints
@router.post(
    "/{org_id}/members",
    response_model=MembershipRead,
    status_code=status.HTTP_201_CREATED,
)
async def add_organization_member(
    org_id: str,
    member_data: MembershipCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(get_current_user)],
) -> MembershipRead:
    """Add a member to the organization (owner only)."""
    org = await verify_org_access(org_id, current_user, db)

    # Check if user is owner
    membership_result = await db.execute(
        select(Membership).where(
            Membership.org_id == org_id,
            Membership.user_id == str(current_user.id),
        )
    )
    membership = membership_result.scalar_one_or_none()

    if not membership or membership.role != "owner":
        raise HTTPException(status_code=403, detail="Only organization owner can add members")

    # Check if user already a member
    existing = await db.execute(
        select(Membership).where(
            Membership.org_id == org_id,
            Membership.user_id == str(member_data.user_id),
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="User is already a member")

    new_member = Membership(
        org_id=org.id,
        user_id=member_data.user_id,
        role=member_data.role,
    )
    db.add(new_member)
    await db.commit()
    await db.refresh(new_member)
    return MembershipRead.model_validate(new_member)


@router.get(
    "/{org_id}/members",
    response_model=PaginatedResponse[MembershipRead],
)
async def list_organization_members(
    org_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(get_current_user)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> dict[str, Any]:
    """List organization members."""
    await verify_org_access(org_id, current_user, db)

    query = (
        select(Membership)
        .where(Membership.org_id == org_id)
        .order_by(Membership.created_at.desc())
    )
    return await paginate(db, query, page, page_size, MembershipRead)


@router.get(
    "/{org_id}/members/{member_id}",
    response_model=MembershipRead,
)
async def get_organization_member(
    org_id: str,
    member_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(get_current_user)],
) -> MembershipRead:
    """Get a specific organization member."""
    await verify_org_access(org_id, current_user, db)

    result = await db.execute(
        select(Membership).where(
            Membership.id == member_id,
            Membership.org_id == org_id,
        )
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")

    return MembershipRead.model_validate(member)


@router.patch(
    "/{org_id}/members/{member_id}",
    response_model=MembershipRead,
)
async def update_organization_member(
    org_id: str,
    member_id: str,
    member_data: MembershipUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(get_current_user)],
) -> MembershipRead:
    """Update an organization member's role (owner only)."""
    await verify_org_access(org_id, current_user, db)

    # Check if user is owner
    membership_result = await db.execute(
        select(Membership).where(
            Membership.org_id == org_id,
            Membership.user_id == str(current_user.id),
        )
    )
    membership = membership_result.scalar_one_or_none()

    if not membership or membership.role != "owner":
        raise HTTPException(status_code=403, detail="Only organization owner can update members")

    result = await db.execute(
        select(Membership).where(
            Membership.id == member_id,
            Membership.org_id == org_id,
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
    return MembershipRead.model_validate(member)


@router.delete(
    "/{org_id}/members/{member_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_organization_member(
    org_id: str,
    member_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(get_current_user)],
) -> None:
    """Remove a member from the organization (owner only)."""
    await verify_org_access(org_id, current_user, db)

    # Check if user is owner
    membership_result = await db.execute(
        select(Membership).where(
            Membership.org_id == org_id,
            Membership.user_id == str(current_user.id),
        )
    )
    membership = membership_result.scalar_one_or_none()

    if not membership or membership.role != "owner":
        raise HTTPException(status_code=403, detail="Only organization owner can remove members")

    result = await db.execute(
        select(Membership).where(
            Membership.id == member_id,
            Membership.org_id == org_id,
        )
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")

    # Prevent removing the last owner
    if member.role == "owner":
        owner_count = await db.execute(
            select(Membership).where(
                Membership.org_id == org_id,
                Membership.role == "owner",
            )
        )
        if len(owner_count.scalars().all()) <= 1:
            raise HTTPException(status_code=400, detail="Cannot remove the last owner")

    await db.delete(member)
    await db.commit()
