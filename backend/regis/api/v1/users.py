"""User management endpoints."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from regis.api.deps import CurrentUser, get_db
from regis.api.schemas import PaginatedResponse, UserRead, UserUpdate
from regis.core.pagination import paginate
from regis.db.models import User

if TYPE_CHECKING:
    from regis.api.deps import get_db, CurrentUser

router = APIRouter()


@router.get("", response_model=PaginatedResponse[UserRead])
async def list_users(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: CurrentUser,
    page: int = 1,
    page_size: int = 20,
) -> PaginatedResponse[UserRead]:
    """List users (superuser only)."""
    if not current_user.is_superuser:
        raise HTTPException(status_code=403, detail="Superuser access required")

    from regis.db.models import User
    query = select(User).order_by(User.created_at.desc())
    return await paginate(db, query, page, page_size, UserRead)


@router.get("/{user_id}", response_model=UserRead)
async def get_user(user_id: str, db: Annotated[AsyncSession, Depends(get_db)], current_user: CurrentUser) -> UserRead:
    """Get user by ID (superuser or self)."""
    if not current_user.is_superuser and str(current_user.id) != user_id:
        raise HTTPException(status_code=403, detail="Access denied")

    from regis.db.models import User
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    return UserRead.model_validate(user)


@router.patch("/{user_id}", response_model=UserRead)
async def update_user(
    user_id: str,
    user_data: UserUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: CurrentUser,
) -> UserRead:
    """Update user (superuser or self for limited fields)."""
    if not current_user.is_superuser and str(current_user.id) != user_id:
        raise HTTPException(status_code=403, detail="Access denied")

    from regis.db.models import User
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Non-superusers can only update their own full_name
    if not current_user.is_superuser:
        update_data = user_data.model_dump(exclude_unset=True)
        update_data.pop("email", None)
        update_data.pop("is_active", None)
        update_data.pop("is_superuser", None)
    else:
        update_data = user_data.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        setattr(user, field, value)

    await db.commit()
    await db.refresh(user)

    return UserRead.model_validate(user)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(user_id: str, db: Annotated[AsyncSession, Depends(get_db)], current_user: CurrentUser) -> None:
    """Delete user (superuser only)."""
    if not current_user.is_superuser:
        raise HTTPException(status_code=403, detail="Superuser access required")

    from regis.db.models import User
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    await db.delete(user)
    await db.commit()