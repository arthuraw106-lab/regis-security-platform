"""Idempotency endpoints."""

from __future__ import annotations
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from regis.api.deps import CurrentUser, get_db, verify_project_access
from regis.api.schemas import IdempotencyKeyRead, PaginatedResponse
from regis.core.pagination import paginate
from regis.db.models import IdempotencyKey

router = APIRouter()


@router.get("", response_model=PaginatedResponse[IdempotencyKeyRead])
async def list_idempotency_keys(
    project_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: CurrentUser,
    page: int = 1,
    page_size: int = 50,
) -> PaginatedResponse[IdempotencyKeyRead]:
    """List idempotency keys for a project."""
    await verify_project_access(project_id, current_user, db)

    query = (
        select(IdempotencyKey)
        .where(IdempotencyKey.project_id == project_id)
        .order_by(IdempotencyKey.created_at.desc())
    )
    return await paginate(db, query, page, page_size, IdempotencyKeyRead)


@router.get("/{key_id}", response_model=IdempotencyKeyRead)
async def get_idempotency_key(
    project_id: str,
    key_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: CurrentUser,
) -> IdempotencyKeyRead:
    """Get idempotency key by ID."""
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(
        select(IdempotencyKey).where(
            IdempotencyKey.id == key_id, IdempotencyKey.project_id == project_id
        )
    )
    key = result.scalar_one_or_none()
    if not key:
        raise HTTPException(status_code=404, detail="Idempotency key not found")

    return IdempotencyKeyRead.model_validate(key)


@router.delete("/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_idempotency_key(
    project_id: str,
    key_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: CurrentUser,
) -> None:
    """Delete idempotency key."""
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(
        select(IdempotencyKey).where(
            IdempotencyKey.id == key_id, IdempotencyKey.project_id == project_id
        )
    )
    key = result.scalar_one_or_none()
    if not key:
        raise HTTPException(status_code=404, detail="Idempotency key not found")

    await db.delete(key)
    await db.commit()