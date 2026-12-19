"""Notification API endpoints."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from regis.api.deps import get_current_user, get_db
from regis.api.schemas import (
    NotificationRead,
    NotificationUpdate,
    PaginatedNotifications,
    UserRead,
)
from regis.db.session import UnitOfWork
from regis.services.notification import (
    create_notification,
    delete_notification,
    get_notification,
    list_notifications,
    mark_all_as_read,
    mark_as_read,
    get_unread_count,
)

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=PaginatedNotifications)
async def list_notifications_endpoint(
    current_user: Annotated[UserRead, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    project_id: UUID | None = Query(None, description="Filter by project"),
    is_read: bool | None = Query(None, description="Filter by read status"),
    type: str | None = Query(None, description="Filter by notification type"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
):
    """List notifications for the current user."""
    async with UnitOfWork(session=db) as uow:
        items, total = await list_notifications(
            uow,
            user_id=str(current_user.id),
            project_id=str(project_id) if project_id else None,
            is_read=is_read,
            type=type,
            page=page,
            page_size=page_size,
        )
        await uow.commit()

    total_pages = (total + page_size - 1) // page_size if total > 0 else 0
    return PaginatedNotifications(
        items=[NotificationRead.model_validate(n) for n in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/unread-count")
async def get_unread_count_endpoint(
    current_user: Annotated[UserRead, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    project_id: UUID | None = Query(None, description="Filter by project"),
):
    """Get count of unread notifications."""
    async with UnitOfWork(session=db) as uow:
        count = await get_unread_count(uow, str(current_user.id), str(project_id) if project_id else None)
        await uow.commit()

    return {"unread_count": count}


@router.get("/{notification_id}", response_model=NotificationRead)
async def get_notification_endpoint(
    notification_id: UUID,
    current_user: Annotated[UserRead, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Get a specific notification."""
    async with UnitOfWork(session=db) as uow:
        notification = await get_notification(uow, str(notification_id), str(current_user.id))
        if not notification:
            from fastapi import HTTPException

            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
        await uow.commit()

    return NotificationRead.model_validate(notification)


@router.patch("/{notification_id}/read", response_model=NotificationRead)
async def mark_notification_read(
    notification_id: UUID,
    current_user: Annotated[UserRead, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Mark a notification as read."""
    async with UnitOfWork(session=db) as uow:
        notification = await mark_as_read(uow, str(notification_id), str(current_user.id))
        if not notification:
            from fastapi import HTTPException

            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
        await uow.commit()
        # Re-fetch to avoid detached instance issues
        notification = await get_notification(uow, str(notification_id), str(current_user.id))

    return NotificationRead.model_validate(notification)


@router.post("/read-all")
async def mark_all_notifications_read(
    current_user: Annotated[UserRead, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    project_id: UUID | None = Query(None, description="Filter by project"),
):
    """Mark all unread notifications as read."""
    async with UnitOfWork(session=db) as uow:
        count = await mark_all_as_read(uow, str(current_user.id), str(project_id) if project_id else None)
        await uow.commit()

    return {"marked_read": count}


@router.delete("/{notification_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_notification_endpoint(
    notification_id: UUID,
    current_user: Annotated[UserRead, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Delete a notification."""
    async with UnitOfWork(session=db) as uow:
        deleted = await delete_notification(uow, str(notification_id), str(current_user.id))
        if not deleted:
            from fastapi import HTTPException

            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
        await uow.commit()