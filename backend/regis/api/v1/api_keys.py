"""API key management endpoints."""

from __future__ import annotations
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from regis.api.deps import CurrentUser, get_db, verify_project_access
from regis.api.schemas import APIKeyCreate, APIKeyCreateResponse, APIKeyRead, APIKeyUpdate, PaginatedResponse
from regis.core.ids import new_id
from regis.core.security import generate_api_key
from regis.db.models import ApiKey, Project

router = APIRouter()


@router.post("", response_model=APIKeyCreateResponse, status_code=status.HTTP_201_CREATED)
async def create_api_key(
    project_id: str,
    key_data: APIKeyCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: CurrentUser,
) -> APIKeyCreateResponse:
    """Create a new API key for a project."""
    await verify_project_access(project_id, current_user, db)

    from regis.db.models import Project
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    raw_key, key_hash = generate_api_key()

    api_key = ApiKey(
        id=new_id(),
        project_id=project_id,
        user_id=str(current_user.id),
        name=key_data.name,
        prefix=raw_key[:8],
        key_hash=key_hash,
        scopes=key_data.scopes,
        expires_at=key_data.expires_at,
        is_active=True,
    )
    db.add(api_key)
    await db.commit()
    await db.refresh(api_key)

    # Return the raw key only once - construct response manually since key isn't in DB
    return APIKeyCreateResponse(
        id=api_key.id,
        project_id=api_key.project_id,
        user_id=api_key.user_id,
        name=api_key.name,
        prefix=api_key.prefix,
        last_used_at=api_key.last_used_at,
        is_active=api_key.is_active,
        created_at=api_key.created_at,
        updated_at=api_key.updated_at,
        scopes=api_key.scopes,
        expires_at=api_key.expires_at,
        key=raw_key,
    )


@router.get("", response_model=PaginatedResponse[APIKeyRead])
async def list_api_keys(
    project_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: CurrentUser,
    page: int = 1,
    page_size: int = 20,
) -> PaginatedResponse[APIKeyRead]:
    """List API keys for a project."""
    await verify_project_access(project_id, current_user, db)

    from regis.core.pagination import paginate

    query = (
        select(ApiKey)
        .where(ApiKey.project_id == project_id)
        .order_by(ApiKey.created_at.desc())
    )
    return await paginate(db, query, page, page_size, APIKeyRead)


@router.get("/{key_id}", response_model=APIKeyRead)
async def get_api_key(
    project_id: str,
    key_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: CurrentUser,
) -> APIKeyRead:
    """Get API key by ID."""
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(
        select(ApiKey).where(ApiKey.id == key_id, ApiKey.project_id == project_id)
    )
    api_key = result.scalar_one_or_none()
    if not api_key:
        raise HTTPException(status_code=404, detail="API key not found")

    return APIKeyRead.model_validate(api_key)


@router.patch("/{key_id}", response_model=APIKeyRead)
async def update_api_key(
    project_id: str,
    key_id: str,
    key_data: APIKeyUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: CurrentUser,
) -> APIKeyRead:
    """Enable/disable API key."""
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(
        select(ApiKey).where(ApiKey.id == key_id, ApiKey.project_id == project_id)
    )
    api_key = result.scalar_one_or_none()
    if not api_key:
        raise HTTPException(status_code=404, detail="API key not found")

    api_key.is_active = key_data.is_active
    await db.commit()
    await db.refresh(api_key)

    return APIKeyRead.model_validate(api_key)


@router.delete("/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_api_key(
    project_id: str,
    key_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: CurrentUser,
) -> None:
    """Delete API key."""
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(
        select(ApiKey).where(ApiKey.id == key_id, ApiKey.project_id == project_id)
    )
    api_key = result.scalar_one_or_none()
    if not api_key:
        raise HTTPException(status_code=404, detail="API key not found")

    await db.delete(api_key)
    await db.commit()