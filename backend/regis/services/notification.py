"""Notification service for in-app notifications."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from regis.db.models import Notification, NotificationType, User
from regis.db.session import UnitOfWork

# IDs are UUIDv7 strings in this codebase
UserID = str
ProjectID = str
NotificationID = str


async def create_notification(
    uow: UnitOfWork,
    user_id: UserID,
    type: NotificationType,
    title: str,
    message: str,
    project_id: ProjectID | None = None,
    data: dict[str, Any] | None = None,
) -> Notification:
    """Create a notification for a user."""
    notification = Notification(
        user_id=user_id,
        project_id=project_id,
        type=type,
        title=title,
        message=message,
        data=data or {},
    )
    uow.session.add(notification)
    await uow.flush()
    return notification


async def create_notification_bulk(
    uow: UnitOfWork,
    user_ids: list[UserID],
    type: NotificationType,
    title: str,
    message: str,
    project_id: ProjectID | None = None,
    data: dict[str, Any] | None = None,
) -> list[Notification]:
    """Create notifications for multiple users."""
    notifications = []
    for user_id in user_ids:
        notification = Notification(
            user_id=user_id,
            project_id=project_id,
            type=type,
            title=title,
            message=message,
            data=data or {},
        )
        uow.session.add(notification)
        notifications.append(notification)
    await uow.flush()
    return notifications


async def get_notification(
    uow: UnitOfWork,
    notification_id: NotificationID,
    user_id: UserID,
) -> Notification | None:
    """Get a notification by ID for a specific user."""
    result = await uow.session.execute(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.user_id == user_id,
        )
    )
    return result.scalar_one_or_none()


async def list_notifications(
    uow: UnitOfWork,
    user_id: UserID,
    project_id: ProjectID | None = None,
    is_read: bool | None = None,
    type: NotificationType | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Notification], int]:
    """List notifications for a user with filters."""
    query = select(Notification).where(Notification.user_id == user_id)

    if project_id:
        query = query.where(Notification.project_id == project_id)
    if is_read is not None:
        query = query.where(Notification.is_read == is_read)
    if type:
        query = query.where(Notification.type == type)

    # Total count
    count_query = select(func.count()).select_from(query.subquery())
    total = (await uow.session.execute(count_query)).scalar_one()

    # Paginated results
    query = query.order_by(desc(Notification.created_at)).offset((page - 1) * page_size).limit(page_size)
    result = await uow.session.execute(query)
    items = result.scalars().all()

    return list(items), total


async def mark_as_read(
    uow: UnitOfWork,
    notification_id: NotificationID,
    user_id: UserID,
) -> Notification | None:
    """Mark a notification as read."""
    notification = await get_notification(uow, notification_id, user_id)
    if notification and not notification.is_read:
        notification.is_read = True
        notification.read_at = datetime.now(UTC)
        await uow.flush()
    return notification


async def mark_all_as_read(
    uow: UnitOfWork,
    user_id: UserID,
    project_id: ProjectID | None = None,
) -> int:
    """Mark all unread notifications as read for a user."""
    query = select(Notification).where(
        Notification.user_id == user_id,
        Notification.is_read == False,
    )
    if project_id:
        query = query.where(Notification.project_id == project_id)

    result = await uow.session.execute(query)
    notifications = result.scalars().all()

    count = 0
    for notification in notifications:
        notification.is_read = True
        notification.read_at = datetime.now(UTC)
        count += 1

    if count > 0:
        await uow.flush()

    return count


async def get_unread_count(
    uow: UnitOfWork,
    user_id: UserID,
    project_id: ProjectID | None = None,
) -> int:
    """Get count of unread notifications for a user."""
    query = select(func.count(Notification.id)).where(
        Notification.user_id == user_id,
        Notification.is_read == False,
    )
    if project_id:
        query = query.where(Notification.project_id == project_id)

    result = await uow.session.execute(query)
    return result.scalar_one()


async def delete_notification(
    uow: UnitOfWork,
    notification_id: NotificationID,
    user_id: UserID,
) -> bool:
    """Delete a notification."""
    notification = await get_notification(uow, notification_id, user_id)
    if notification:
        await uow.session.delete(notification)
        await uow.flush()
        return True
    return False


async def create_approval_notification(
    uow: UnitOfWork,
    approver_ids: list[UserID],
    requester_id: UserID,
    project_id: ProjectID,
    scope_name: str,
    action_type: str,
) -> list[Notification]:
    """Create approval request notifications for approvers."""
    return await create_notification_bulk(
        uow,
        user_ids=approver_ids,
        type=NotificationType.APPROVAL_REQUESTED,
        title="Approval Requested",
        message=f"{action_type} requested for scope '{scope_name}' by {requester_id}",
        project_id=project_id,
        data={
            "scope_name": scope_name,
            "action_type": action_type,
            "requester_id": str(requester_id),
        },
    )


async def create_approval_decided_notification(
    uow: UnitOfWork,
    requester_id: UserID,
    project_id: ProjectID,
    scope_name: str,
    approved: bool,
    approver_id: UserID,
) -> Notification:
    """Create notification for approval decision."""
    return await create_notification(
        uow,
        user_id=requester_id,
        type=NotificationType.APPROVAL_DECIDED,
        title="Approval Decided",
        message=f"Scope '{scope_name}' {'approved' if approved else 'rejected'}",
        project_id=project_id,
        data={
            "scope_name": scope_name,
            "approved": approved,
            "approver_id": str(approver_id),
        },
    )


async def create_budget_warning_notification(
    uow: UnitOfWork,
    user_ids: list[UserID],
    project_id: ProjectID,
    current_spent: float,
    budget_limit: float,
    period: str,
) -> list[Notification]:
    """Create budget warning notifications."""
    pct = (current_spent / budget_limit) * 100 if budget_limit > 0 else 0
    return await create_notification_bulk(
        uow,
        user_ids=user_ids,
        type=NotificationType.BUDGET_WARNING,
        title="Budget Alert",
        message=f"Project budget {pct:.0f}% used this {period} (${current_spent:.2f} / ${budget_limit:.2f})",
        project_id=project_id,
        data={
            "current_spent": current_spent,
            "budget_limit": budget_limit,
            "period": period,
            "percentage": pct,
        },
    )


async def create_scope_expiring_notification(
    uow: UnitOfWork,
    user_ids: list[UserID],
    project_id: ProjectID,
    scope_name: str,
    expires_at: datetime,
) -> list[Notification]:
    """Create scope expiring notifications."""
    return await create_notification_bulk(
        uow,
        user_ids=user_ids,
        type=NotificationType.SCOPE_EXPIRING,
        title="Scope Expiring Soon",
        message=f"Scope '{scope_name}' expires on {expires_at.strftime('%Y-%m-%d')}",
        project_id=project_id,
        data={
            "scope_name": scope_name,
            "expires_at": expires_at.isoformat(),
        },
    )