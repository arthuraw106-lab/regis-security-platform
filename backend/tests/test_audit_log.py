"""Tests for audit log endpoints."""

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from regis.db.models import AuditLog, Project, ProjectMember, User
from regis.core.ids import new_id
from regis.core.security import hash_password, create_access_token
from regis.services.audit_log import create_audit_log
from regis.db.session import UnitOfWork


class TestAuditLogs:
    """Test audit log endpoints."""

    @pytest.mark.asyncio
    async def test_list_audit_logs_empty(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
    ):
        """List audit logs for a project with no logs."""
        response = await client.get(
            f"/api/v1/projects/{project_with_budget.id}/audit-logs",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 0
        assert data["items"] == []

    @pytest.mark.asyncio
    async def test_list_audit_logs_with_data(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        db_session: AsyncSession,
    ):
        """List audit logs with existing data."""
        # Create audit logs directly via service
        async with UnitOfWork(session=db_session) as uow:
            await create_audit_log(
                uow,
                action="test.action",
                project_id=project_with_budget.id,
                user_id=None,
                resource_type="test",
                resource_id="123",
                details={"key": "value"},
            )
            await create_audit_log(
                uow,
                action="test.action2",
                project_id=project_with_budget.id,
                user_id=None,
                resource_type="test",
                resource_id="456",
                details={"key": "value2"},
            )
            await uow.commit()

        response = await client.get(
            f"/api/v1/projects/{project_with_budget.id}/audit-logs",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 2
        assert len(data["items"]) == 2
        # Should be ordered by created_at desc
        assert data["items"][0]["action"] == "test.action2"
        assert data["items"][1]["action"] == "test.action"

    @pytest.mark.asyncio
    async def test_list_audit_logs_filter_by_action(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        db_session: AsyncSession,
    ):
        """Filter audit logs by action."""
        async with UnitOfWork(session=db_session) as uow:
            await create_audit_log(
                uow, action="user.login", project_id=project_with_budget.id
            )
            await create_audit_log(
                uow, action="user.logout", project_id=project_with_budget.id
            )
            await create_audit_log(
                uow, action="user.login", project_id=project_with_budget.id
            )
            await uow.commit()

        response = await client.get(
            f"/api/v1/projects/{project_with_budget.id}/audit-logs?action=user.login",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 2
        for item in data["items"]:
            assert item["action"] == "user.login"

    @pytest.mark.asyncio
    async def test_list_audit_logs_pagination(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        db_session: AsyncSession,
    ):
        """Test audit logs pagination."""
        async with UnitOfWork(session=db_session) as uow:
            for i in range(5):
                await create_audit_log(
                    uow, action=f"test.action{i}", project_id=project_with_budget.id
                )
            await uow.commit()

        response = await client.get(
            f"/api/v1/projects/{project_with_budget.id}/audit-logs?page=1&page_size=2",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 5
        assert len(data["items"]) == 2
        assert data["page"] == 1
        assert data["page_size"] == 2

    @pytest.mark.asyncio
    async def test_get_audit_log_success(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        db_session: AsyncSession,
    ):
        """Get a specific audit log by ID."""
        async with UnitOfWork(session=db_session) as uow:
            await create_audit_log(
                uow,
                action="test.get",
                project_id=project_with_budget.id,
                details={"test": "data"},
            )
            await uow.commit()

        # Get the log ID
        result = await db_session.execute(
            select(AuditLog).where(AuditLog.project_id == project_with_budget.id)
        )
        log = result.scalar_one()

        response = await client.get(
            f"/api/v1/projects/{project_with_budget.id}/audit-logs/{log.id}",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == str(log.id)
        assert data["action"] == "test.get"
        assert data["details"] == {"test": "data"}

    @pytest.mark.asyncio
    async def test_get_audit_log_not_found(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
    ):
        """Non-existent audit log returns 404."""
        response = await client.get(
            f"/api/v1/projects/{project_with_budget.id}/audit-logs/00000000-0000-0000-0000-000000000000",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_audit_log_forbidden(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        db_session: AsyncSession,
        member_token: str,
    ):
        """Regular member without project access cannot view audit logs."""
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
            f"/api/v1/projects/{project_with_budget.id}/audit-logs",
            headers={"Authorization": f"Bearer {non_member_token}"},
        )
        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_audit_log_cross_project_isolation(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        project_without_budget: Project,
        member_token: str,
        db_session: AsyncSession,
    ):
        """Audit logs are isolated per project."""
        async with UnitOfWork(session=db_session) as uow:
            await create_audit_log(
                uow,
                action="project1.action",
                project_id=project_with_budget.id,
            )
            await create_audit_log(
                uow,
                action="project2.action",
                project_id=project_without_budget.id,
            )
            await uow.commit()

        # Query project 1 logs
        response = await client.get(
            f"/api/v1/projects/{project_with_budget.id}/audit-logs",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert data["items"][0]["action"] == "project1.action"

    @pytest.mark.asyncio
    async def test_audit_log_details_json(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        db_session: AsyncSession,
    ):
        """Audit log details field stores JSON correctly."""
        async with UnitOfWork(session=db_session) as uow:
            details = {
                "nested": {"key": "value"},
                "array": [1, 2, 3],
                "string": "test",
                "number": 42,
                "bool": True,
                "null": None,
            }
            await create_audit_log(
                uow,
                action="test.json",
                project_id=project_with_budget.id,
                details=details,
            )
            await uow.commit()

        response = await client.get(
            f"/api/v1/projects/{project_with_budget.id}/audit-logs",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["items"][0]["details"] == details


class TestAuditLogService:
    """Test audit log service directly."""

    @pytest.mark.asyncio
    async def test_create_audit_log_service(
        self,
        db_session: AsyncSession,
        project_with_budget: Project,
    ):
        """Create audit log via service."""
        async with UnitOfWork(session=db_session) as uow:
            log = await create_audit_log(
                uow,
                action="service.test",
                project_id=project_with_budget.id,
                user_id=None,
                resource_type="resource",
                resource_id="res-123",
                details={"custom": "data"},
                ip_address="192.168.1.1",
                user_agent="TestAgent/1.0",
            )
            await uow.commit()

        assert log.action == "service.test"
        assert str(log.project_id) == project_with_budget.id
        assert log.resource_type == "resource"
        assert log.resource_id == "res-123"
        assert log.details == {"custom": "data"}
        assert log.ip_address == "192.168.1.1"
        assert log.user_agent == "TestAgent/1.0"

    @pytest.mark.asyncio
    async def test_create_audit_log_without_project(
        self,
        db_session: AsyncSession,
    ):
        """Create audit log without project (system-level)."""
        async with UnitOfWork(session=db_session) as uow:
            log = await create_audit_log(
                uow,
                action="system.startup",
                project_id=None,
                details={"version": "1.0.0"},
            )
            await uow.commit()

        assert log.action == "system.startup"
        assert log.project_id is None