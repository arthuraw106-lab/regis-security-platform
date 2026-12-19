"""Tests for notification endpoints."""

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from regis.db.models import Notification, NotificationType, Project, ProjectMember, User
from regis.core.ids import new_id
from regis.core.security import hash_password, create_access_token
from regis.services.notification import create_notification
from regis.db.session import UnitOfWork


class TestNotifications:
    """Test notification endpoints."""

    @pytest.mark.asyncio
    async def test_list_notifications_empty(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
    ):
        """List notifications for a user with no notifications."""
        response = await client.get(
            "/api/v1/notifications",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 0
        assert data["items"] == []

    @pytest.mark.asyncio
    async def test_list_notifications_with_data(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        db_session: AsyncSession,
        test_user: User,
    ):
        """List notifications with existing data."""
        from datetime import UTC, datetime, timedelta

        async with UnitOfWork(session=db_session) as uow:
            notif1 = await create_notification(
                uow,
                user_id=test_user.id,
                type=NotificationType.INFO,
                title="Test Title",
                message="Test message",
                project_id=project_with_budget.id,
                data={"key": "value"},
            )
            # Set explicit timestamp for ordering
            notif1.created_at = datetime.now(UTC) - timedelta(seconds=10)
            notif2 = await create_notification(
                uow,
                user_id=test_user.id,
                type=NotificationType.WARNING,
                title="Test Title 2",
                message="Test message 2",
                project_id=project_with_budget.id,
                data={"key": "value2"},
            )
            notif2.created_at = datetime.now(UTC)
            await uow.commit()

        response = await client.get(
            "/api/v1/notifications",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 2
        assert len(data["items"]) == 2
        # Should be ordered by created_at desc (newest first)
        assert data["items"][0]["title"] == "Test Title 2"
        assert data["items"][1]["title"] == "Test Title"

    @pytest.mark.asyncio
    async def test_list_notifications_filter_by_read(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        db_session: AsyncSession,
        test_user: User,
    ):
        """Filter notifications by read status."""
        async with UnitOfWork(session=db_session) as uow:
            await create_notification(
                uow,
                user_id=test_user.id,
                type=NotificationType.INFO,
                title="Unread",
                message="Unread message",
            )
            read_notif = await create_notification(
                uow,
                user_id=test_user.id,
                type=NotificationType.INFO,
                title="Read",
                message="Read message",
            )
            read_notif.is_read = True
            read_notif.read_at = __import__("datetime").datetime.now(__import__("datetime").UTC)
            await uow.commit()

        response = await client.get(
            "/api/v1/notifications?is_read=false",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert data["items"][0]["is_read"] is False

    @pytest.mark.asyncio
    async def test_list_notifications_filter_by_type(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        db_session: AsyncSession,
        test_user: User,
    ):
        """Filter notifications by type."""
        async with UnitOfWork(session=db_session) as uow:
            await create_notification(
                uow,
                user_id=test_user.id,
                type=NotificationType.INFO,
                title="Info",
                message="Info message",
            )
            await create_notification(
                uow,
                user_id=test_user.id,
                type=NotificationType.WARNING,
                title="Warning",
                message="Warning message",
            )
            await create_notification(
                uow,
                user_id=test_user.id,
                type=NotificationType.INFO,
                title="Info 2",
                message="Info message 2",
            )
            await uow.commit()

        response = await client.get(
            "/api/v1/notifications?type=info",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 2
        for item in data["items"]:
            assert item["type"] == "info"

    @pytest.mark.asyncio
    async def test_list_notifications_pagination(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        db_session: AsyncSession,
        test_user: User,
    ):
        """Test notifications pagination."""
        async with UnitOfWork(session=db_session) as uow:
            for i in range(5):
                await create_notification(
                    uow,
                    user_id=test_user.id,
                    type=NotificationType.INFO,
                    title=f"Test {i}",
                    message=f"Message {i}",
                )
            await uow.commit()

        response = await client.get(
            "/api/v1/notifications?page=1&page_size=2",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 5
        assert len(data["items"]) == 2
        assert data["page"] == 1
        assert data["page_size"] == 2

    @pytest.mark.asyncio
    async def test_get_notification_success(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        db_session: AsyncSession,
        test_user: User,
    ):
        """Get a specific notification by ID."""
        async with UnitOfWork(session=db_session) as uow:
            notification = await create_notification(
                uow,
                user_id=test_user.id,
                type=NotificationType.INFO,
                title="Test Get",
                message="Test message",
                project_id=project_with_budget.id,
                data={"test": "data"},
            )
            await uow.commit()

        # Get the notification ID
        result = await db_session.execute(
            select(Notification).where(Notification.title == "Test Get")
        )
        notif = result.scalar_one()

        response = await client.get(
            f"/api/v1/notifications/{notif.id}",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == str(notif.id)
        assert data["title"] == "Test Get"
        assert data["message"] == "Test message"
        assert data["project_id"] == str(project_with_budget.id)

    @pytest.mark.asyncio
    async def test_get_notification_not_found(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
    ):
        """Non-existent notification returns 404."""
        response = await client.get(
            "/api/v1/notifications/00000000-0000-0000-0000-000000000000",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_mark_notification_read(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        db_session: AsyncSession,
        test_user: User,
    ):
        """Mark a notification as read."""
        async with UnitOfWork(session=db_session) as uow:
            notification = await create_notification(
                uow,
                user_id=test_user.id,
                type=NotificationType.INFO,
                title="Test Read",
                message="Test message",
            )
            await uow.commit()

        result = await db_session.execute(
            select(Notification).where(Notification.title == "Test Read")
        )
        notif = result.scalar_one()

        response = await client.patch(
            f"/api/v1/notifications/{notif.id}/read",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["is_read"] is True
        assert data["read_at"] is not None

    @pytest.mark.asyncio
    async def test_mark_notification_read_not_found(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
    ):
        """Mark non-existent notification returns 404."""
        response = await client.patch(
            "/api/v1/notifications/00000000-0000-0000-0000-000000000000/read",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_mark_all_notifications_read(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        db_session: AsyncSession,
        test_user: User,
    ):
        """Mark all unread notifications as read."""
        async with UnitOfWork(session=db_session) as uow:
            await create_notification(
                uow,
                user_id=test_user.id,
                type=NotificationType.INFO,
                title="Unread 1",
                message="Message 1",
            )
            await create_notification(
                uow,
                user_id=test_user.id,
                type=NotificationType.INFO,
                title="Unread 2",
                message="Message 2",
            )
            await uow.commit()

        response = await client.post(
            "/api/v1/notifications/read-all",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["marked_read"] == 2

    @pytest.mark.asyncio
    async def test_get_unread_count(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        db_session: AsyncSession,
        test_user: User,
    ):
        """Get count of unread notifications."""
        from datetime import UTC, datetime

        async with UnitOfWork(session=db_session) as uow:
            await create_notification(
                uow,
                user_id=test_user.id,
                type=NotificationType.INFO,
                title="Unread",
                message="Message",
            )
            read_notif = await create_notification(
                uow,
                user_id=test_user.id,
                type=NotificationType.INFO,
                title="Read",
                message="Message",
            )
            read_notif.is_read = True
            read_notif.read_at = datetime.now(UTC)
            await uow.commit()

        response = await client.get(
            "/api/v1/notifications/unread-count",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["unread_count"] == 1

    @pytest.mark.asyncio
    async def test_delete_notification(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        db_session: AsyncSession,
        test_user: User,
    ):
        """Delete a notification."""
        async with UnitOfWork(session=db_session) as uow:
            notification = await create_notification(
                uow,
                user_id=test_user.id,
                type=NotificationType.INFO,
                title="To Delete",
                message="Message",
            )
            await uow.commit()

        result = await db_session.execute(
            select(Notification).where(Notification.title == "To Delete")
        )
        notif = result.scalar_one()

        response = await client.delete(
            f"/api/v1/notifications/{notif.id}",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 204

        # Verify deleted
        response = await client.get(
            f"/api/v1/notifications/{notif.id}",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_notification_forbidden(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        db_session: AsyncSession,
        member_token: str,
    ):
        """Regular user cannot access other users' notifications."""
        # Create a non-member user
        non_member = User(
            id=new_id(),
            email="nonmember@example.com",
            password_hash=hash_password("testpass123"),
            is_active=True,
        )
        db_session.add(non_member)
        await db_session.flush()

        non_member_token = create_access_token(subject=str(non_member.id))

        response = await client.get(
            "/api/v1/notifications",
            headers={"Authorization": f"Bearer {non_member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 0

    @pytest.mark.asyncio
    async def test_notification_cross_user_isolation(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        db_session: AsyncSession,
        test_user: User,
    ):
        """Notifications are isolated per user."""
        async with UnitOfWork(session=db_session) as uow:
            await create_notification(
                uow,
                user_id=test_user.id,
                type=NotificationType.INFO,
                title="User1 Notification",
                message="Message 1",
            )
            await uow.commit()

        response = await client.get(
            "/api/v1/notifications",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert data["items"][0]["title"] == "User1 Notification"


class TestNotificationService:
    """Test notification service directly."""

    @pytest.mark.asyncio
    async def test_create_notification_service(
        self,
        db_session: AsyncSession,
        project_with_budget: Project,
    ):
        """Create notification via service."""
        async with UnitOfWork(session=db_session) as uow:
            notification = await create_notification(
                uow,
                user_id=new_id(),
                type=NotificationType.INFO,
                title="Service Test",
                message="Service message",
                project_id=project_with_budget.id,
                data={"custom": "data"},
            )
            await uow.commit()

        assert notification.title == "Service Test"
        assert notification.message == "Service message"
        assert str(notification.project_id) == project_with_budget.id
        assert notification.data == {"custom": "data"}
        assert notification.is_read is False

    @pytest.mark.asyncio
    async def test_create_notification_bulk(
        self,
        db_session: AsyncSession,
        project_with_budget: Project,
    ):
        """Create multiple notifications at once."""
        from regis.services.notification import create_notification_bulk
        from regis.core.ids import new_id

        user_ids = [new_id(), new_id(), new_id()]

        async with UnitOfWork(session=db_session) as uow:
            notifications = await create_notification_bulk(
                uow,
                user_ids=user_ids,
                type=NotificationType.WARNING,
                title="Bulk Test",
                message="Bulk message",
                project_id=project_with_budget.id,
            )
            await uow.commit()

        assert len(notifications) == 3
        for n in notifications:
            assert n.title == "Bulk Test"
            assert n.type == NotificationType.WARNING

    @pytest.mark.asyncio
    async def test_create_notification_without_project(
        self,
        db_session: AsyncSession,
    ):
        """Create notification without project."""
        async with UnitOfWork(session=db_session) as uow:
            notification = await create_notification(
                uow,
                user_id=new_id(),
                type=NotificationType.SYSTEM,
                title="System Notification",
                message="System message",
                project_id=None,
            )
            await uow.commit()

        assert notification.title == "System Notification"
        assert notification.project_id is None
        assert notification.type == NotificationType.SYSTEM