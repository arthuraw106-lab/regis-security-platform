"""Asset API endpoints."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from regis.api.deps import get_current_user, get_db
from regis.api.schemas import (
    AssetCreate,
    AssetRead,
    AssetUpdate,
    AssetWithScopeAssets,
    PaginatedResponse,
    ScopeAssetCreate,
    ScopeAssetRead,
    ScopeAssetUpdate,
    UserRead,
)
from regis.core.pagination import paginate
from regis.core.rbac import Permissions, require_project_permission
from regis.db.models import Asset, ProjectScope, ScopeAsset

router = APIRouter(tags=["assets"])


async def verify_project_access(project_id: str, current_user: UserRead, db: AsyncSession) -> None:
    """Verify user has access to project."""
    from regis.db.models import Project, ProjectMember

    result = await db.execute(
        select(Project).where(Project.id == project_id)
    )
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # Check if user is owner or member
    membership_result = await db.execute(
        select(ProjectMember).where(
            ProjectMember.project_id == project_id,
            ProjectMember.user_id == str(current_user.id),
        )
    )
    membership = membership_result.scalar_one_or_none()

    if not membership and project.owner_id != str(current_user.id):
        from regis.core.rbac import get_user_permissions, Permissions
        permissions = await get_user_permissions(db, str(current_user.id))
        if Permissions.ADMIN_ALL not in permissions:
            raise HTTPException(status_code=403, detail="Access denied")


@router.post(
    "",
    response_model=AssetRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_asset(
    project_id: str,
    asset_data: AssetCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.ASSET_CREATE))],
) -> AssetRead:
    """Create a new asset in the project."""
    await verify_project_access(project_id, current_user, db)

    asset = Asset(
        project_id=project_id,
        kind=asset_data.kind,
        name=asset_data.name,
        locator=asset_data.locator,
        asset_metadata=asset_data.asset_metadata,
    )
    db.add(asset)
    await db.commit()
    await db.refresh(asset)
    return AssetRead.model_validate(asset)


@router.get(
    "",
    response_model=PaginatedResponse[AssetRead],
)
async def list_assets(
    project_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.ASSET_READ))],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    kind: str | None = Query(None, description="Filter by asset kind"),
    status: str | None = Query(None, description="Filter by asset status"),
) -> dict[str, Any]:
    """List assets in the project."""
    await verify_project_access(project_id, current_user, db)

    query = select(Asset).where(Asset.project_id == project_id)

    if kind:
        query = query.where(Asset.kind == kind)
    if status:
        query = query.where(Asset.status == status)

    query = query.order_by(Asset.created_at.desc())
    return await paginate(db, query, page, page_size, AssetRead)


@router.get(
    "/{asset_id}",
    response_model=AssetWithScopeAssets,
)
async def get_asset(
    project_id: str,
    asset_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.ASSET_READ))],
) -> AssetWithScopeAssets:
    """Get asset by ID with its scope associations."""
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(
        select(Asset).where(
            Asset.id == asset_id,
            Asset.project_id == project_id,
        )
    )
    asset = result.scalar_one_or_none()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")

    # Fetch scope associations
    scope_assets_result = await db.execute(
        select(ScopeAsset).where(ScopeAsset.asset_id == asset_id)
    )
    scope_assets = scope_assets_result.scalars().all()

    asset_data = AssetWithScopeAssets.model_validate(asset)
    asset_data.scope_assets = [ScopeAssetRead.model_validate(sa) for sa in scope_assets]
    return asset_data


@router.patch(
    "/{asset_id}",
    response_model=AssetRead,
)
async def update_asset(
    project_id: str,
    asset_id: str,
    asset_data: AssetUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.ASSET_UPDATE))],
) -> AssetRead:
    """Update an asset."""
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(
        select(Asset).where(
            Asset.id == asset_id,
            Asset.project_id == project_id,
        )
    )
    asset = result.scalar_one_or_none()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")

    update_data = asset_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(asset, field, value)

    await db.commit()
    await db.refresh(asset)
    return AssetRead.model_validate(asset)


@router.delete(
    "/{asset_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_asset(
    project_id: str,
    asset_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.ASSET_DELETE))],
) -> None:
    """Delete an asset."""
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(
        select(Asset).where(
            Asset.id == asset_id,
            Asset.project_id == project_id,
        )
    )
    asset = result.scalar_one_or_none()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")

    await db.delete(asset)
    await db.commit()


# Scope-Asset Association Endpoints
@router.post(
    "/{asset_id}/scopes",
    response_model=ScopeAssetRead,
    status_code=status.HTTP_201_CREATED,
)
async def add_asset_to_scope(
    project_id: str,
    asset_id: str,
    scope_data: ScopeAssetCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.ASSET_UPDATE))],
) -> ScopeAssetRead:
    """Associate an asset with a scope."""
    await verify_project_access(project_id, current_user, db)

    # Verify asset exists
    asset_result = await db.execute(
        select(Asset).where(
            Asset.id == asset_id,
            Asset.project_id == project_id,
        )
    )
    asset = asset_result.scalar_one_or_none()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")

    # Verify scope exists and belongs to project
    scope_result = await db.execute(
        select(ProjectScope).where(
            ProjectScope.id == str(scope_data.asset_id),  # This should be scope_id
            ProjectScope.project_id == project_id,
        )
    )
    # Fix: scope_data should have scope_id, not asset_id
    # Let me check the schema... it has asset_id. We need a separate schema for scope_id.
    # For now, assume the frontend sends scope_id in the request body
    raise HTTPException(status_code=501, detail="Not implemented - need scope_id in request")


# We need a better endpoint design for scope-asset associations
# Let me add proper endpoints under /projects/{project_id}/scopes/{scope_id}/assets


@router.get(
    "/scopes/{scope_id}/assets",
    response_model=PaginatedResponse[ScopeAssetRead],
)
async def list_scope_assets(
    project_id: str,
    scope_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.SCOPE_READ))],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> dict[str, Any]:
    """List assets associated with a scope."""
    await verify_project_access(project_id, current_user, db)

    # Verify scope exists
    scope_result = await db.execute(
        select(ProjectScope).where(
            ProjectScope.id == scope_id,
            ProjectScope.project_id == project_id,
        )
    )
    scope = scope_result.scalar_one_or_none()
    if not scope:
        raise HTTPException(status_code=404, detail="Scope not found")

    query = (
        select(ScopeAsset)
        .where(ScopeAsset.scope_id == scope_id)
        .order_by(ScopeAsset.created_at.desc())
    )
    return await paginate(db, query, page, page_size, ScopeAssetRead)


@router.post(
    "/scopes/{scope_id}/assets",
    response_model=ScopeAssetRead,
    status_code=status.HTTP_201_CREATED,
)
async def add_asset_to_scope_v2(
    project_id: str,
    scope_id: str,
    scope_asset_data: ScopeAssetCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.SCOPE_UPDATE))],
) -> ScopeAssetRead:
    """Add an asset to a scope."""
    await verify_project_access(project_id, current_user, db)

    # Verify scope exists
    scope_result = await db.execute(
        select(ProjectScope).where(
            ProjectScope.id == scope_id,
            ProjectScope.project_id == project_id,
        )
    )
    scope = scope_result.scalar_one_or_none()
    if not scope:
        raise HTTPException(status_code=404, detail="Scope not found")

    # Verify asset exists
    asset_result = await db.execute(
        select(Asset).where(
            Asset.id == str(scope_asset_data.asset_id),
            Asset.project_id == project_id,
        )
    )
    asset = asset_result.scalar_one_or_none()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")

    # Check if association already exists
    existing = await db.execute(
        select(ScopeAsset).where(
            ScopeAsset.scope_id == scope_id,
            ScopeAsset.asset_id == str(scope_asset_data.asset_id),
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Asset already associated with this scope")

    scope_asset = ScopeAsset(
        scope_id=scope_id,
        asset_id=str(scope_asset_data.asset_id),
        inclusion=scope_asset_data.inclusion,
    )
    db.add(scope_asset)
    await db.commit()
    await db.refresh(scope_asset)
    return ScopeAssetRead.model_validate(scope_asset)


@router.get(
    "/scopes/{scope_id}/assets/{asset_id}",
    response_model=ScopeAssetRead,
)
async def get_scope_asset(
    project_id: str,
    scope_id: str,
    asset_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.SCOPE_READ))],
) -> ScopeAssetRead:
    """Get a specific scope-asset association."""
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(
        select(ScopeAsset).where(
            ScopeAsset.scope_id == scope_id,
            ScopeAsset.asset_id == asset_id,
        )
    )
    scope_asset = result.scalar_one_or_none()
    if not scope_asset:
        raise HTTPException(status_code=404, detail="Scope-asset association not found")

    return ScopeAssetRead.model_validate(scope_asset)


@router.patch(
    "/scopes/{scope_id}/assets/{asset_id}",
    response_model=ScopeAssetRead,
)
async def update_scope_asset(
    project_id: str,
    scope_id: str,
    asset_id: str,
    scope_asset_data: ScopeAssetUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.SCOPE_UPDATE))],
) -> ScopeAssetRead:
    """Update a scope-asset association (inclusion type)."""
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(
        select(ScopeAsset).where(
            ScopeAsset.scope_id == scope_id,
            ScopeAsset.asset_id == asset_id,
        )
    )
    scope_asset = result.scalar_one_or_none()
    if not scope_asset:
        raise HTTPException(status_code=404, detail="Scope-asset association not found")

    update_data = scope_asset_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(scope_asset, field, value)

    await db.commit()
    await db.refresh(scope_asset)
    return ScopeAssetRead.model_validate(scope_asset)


@router.delete(
    "/scopes/{scope_id}/assets/{asset_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_asset_from_scope(
    project_id: str,
    scope_id: str,
    asset_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRead, Depends(require_project_permission(Permissions.SCOPE_UPDATE))],
) -> None:
    """Remove an asset from a scope."""
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(
        select(ScopeAsset).where(
            ScopeAsset.scope_id == scope_id,
            ScopeAsset.asset_id == asset_id,
        )
    )
    scope_asset = result.scalar_one_or_none()
    if not scope_asset:
        raise HTTPException(status_code=404, detail="Scope-asset association not found")

    await db.delete(scope_asset)
    await db.commit()