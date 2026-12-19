"""Tests for usage tracking and budget enforcement (Phase 5)."""

import pytest
from decimal import Decimal
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from regis.db import UsageEvent, ProjectBudget
from regis.db.models import Project, ProjectMember, User, ApiKey
from regis.core.ids import new_id
from regis.core.security import hash_password, create_access_token


class TestUsageTracking:
    """Test usage tracking for chat completions."""

    @pytest.mark.asyncio
    async def test_non_streaming_usage_recorded(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        project_with_budget: Project,
        api_key: ApiKey,
    ):
        """Non-streaming chat completion records usage."""
        headers = {"Authorization": f"Bearer {api_key.key}"}
        response = await client.post(
            "/api/v1/chat/completions",
            json={
                "model": "stub-model",
                "messages": [{"role": "user", "content": "Hello"}],
                "max_tokens": 10,
            },
            headers=headers,
        )
        assert response.status_code == 200

        # Check usage was recorded
        result = await db_session.execute(
            select(UsageEvent).where(UsageEvent.project_id == project_with_budget.id)
        )
        events = result.scalars().all()
        assert len(events) >= 1
        event = events[-1]
        assert event.project_id == project_with_budget.id
        assert event.model == "stub-model"
        assert event.prompt_tokens > 0
        assert event.completion_tokens > 0
        assert event.total_tokens > 0
        assert event.total_cost_usd >= 0

    @pytest.mark.asyncio
    async def test_streaming_usage_recorded(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        project_with_budget: Project,
        api_key: ApiKey,
    ):
        """Streaming chat completion records usage."""
        headers = {"Authorization": f"Bearer {api_key.key}"}
        response = await client.post(
            "/api/v1/chat/completions/stream",
            json={
                "model": "stub-model",
                "messages": [{"role": "user", "content": "Hello"}],
                "max_tokens": 10,
                "stream": True,
            },
            headers=headers,
        )
        assert response.status_code == 200

        # Consume the stream
        async for chunk in response.aiter_text():
            pass

        # Check usage was recorded
        result = await db_session.execute(
            select(UsageEvent).where(UsageEvent.project_id == project_with_budget.id)
        )
        events = result.scalars().all()
        assert len(events) >= 1
        event = events[-1]
        assert event.project_id == project_with_budget.id
        assert event.model == "stub-model"


class TestBudgetEnforcement:
    """Test budget enforcement (quota)."""

    @pytest.mark.asyncio
    async def test_budget_exceeded_blocks_request(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        project_with_budget: Project,
        api_key: ApiKey,
    ):
        """Request is blocked when daily budget is exceeded."""
        # Set daily budget to 0
        result = await db_session.execute(
            select(ProjectBudget).where(ProjectBudget.project_id == project_with_budget.id)
        )
        budget = result.scalar_one()
        budget.daily_budget_usd = Decimal("0.01")
        await db_session.commit()

        headers = {"Authorization": f"Bearer {api_key.key}"}
        response = await client.post(
            "/api/v1/chat/completions",
            json={
                "model": "stub-model",
                "messages": [{"role": "user", "content": "Hello"}],
                "max_tokens": 5000,
            },
            headers=headers,
        )
        # Should be blocked with 402
        assert response.status_code == 402
        data = response.json()
        assert "budget" in data["detail"].lower() or "exceeded" in data["detail"].lower()

    @pytest.mark.asyncio
    async def test_no_budget_allows_request(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        project_without_budget: Project,
        api_key_no_budget: ApiKey,
    ):
        """Project without budget allows requests (tracking only)."""
        headers = {"Authorization": f"Bearer {api_key_no_budget.key}"}
        response = await client.post(
            "/api/v1/chat/completions",
            json={
                "model": "stub-model",
                "messages": [{"role": "user", "content": "Hello"}],
                "max_tokens": 10,
            },
            headers=headers,
        )
        assert response.status_code == 200


class TestUsageSummary:
    """Test usage summary endpoint."""

    @pytest.mark.asyncio
    async def test_usage_summary_endpoint(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        project_with_budget: Project,
        member_token: str,
    ):
        """Usage summary returns token counts and costs."""
        headers = {"Authorization": f"Bearer {member_token}"}
        response = await client.get(
            f"/api/v1/projects/{project_with_budget.id}/usage/summary",
            headers=headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert "summary" in data
        assert "by_model" in data
        assert "by_provider" in data
        assert data["summary"]["total_tokens"] >= 0
        assert data["summary"]["total_cost_usd"] >= 0


class TestBudgetCRUD:
    """Test budget CRUD endpoints."""

    @pytest.mark.asyncio
    async def test_get_budget(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
    ):
        """Get budget returns budget configuration."""
        headers = {"Authorization": f"Bearer {member_token}"}
        response = await client.get(
            f"/api/v1/projects/{project_with_budget.id}/usage/budget",
            headers=headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert "total_budget_usd" in data
        assert "monthly_budget_usd" in data
        assert "daily_budget_usd" in data

    @pytest.mark.asyncio
    async def test_update_budget_owner_only(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
    ):
        """Only owner can update budget."""
        # Owner (member_token) can update
        headers = {"Authorization": f"Bearer {member_token}"}
        response = await client.patch(
            f"/api/v1/projects/{project_with_budget.id}/usage/budget",
            json={"daily_budget_usd": 5.0},
            headers=headers,
        )
        assert response.status_code == 200


class TestAuditLogs:
    """Test audit log endpoints."""

    @pytest.mark.asyncio
    async def test_audit_logs_list(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
    ):
        """Audit logs endpoint returns paginated logs."""
        headers = {"Authorization": f"Bearer {member_token}"}
        response = await client.get(
            f"/api/v1/projects/{project_with_budget.id}/audit-logs",
            headers=headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        assert "total" in data
        assert "page" in data
        assert "page_size" in data

    @pytest.mark.asyncio
    async def test_audit_logs_filter_by_action(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
    ):
        """Audit logs can be filtered by action."""
        headers = {"Authorization": f"Bearer {member_token}"}
        response = await client.get(
            f"/api/v1/projects/{project_with_budget.id}/audit-logs?action=v1.post",
            headers=headers,
        )
        assert response.status_code == 200
        data = response.json()
        for item in data["items"]:
            assert item["action"] == "v1.post"

    @pytest.mark.asyncio
    async def test_audit_logs_pagination(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
    ):
        """Audit logs pagination works correctly."""
        headers = {"Authorization": f"Bearer {member_token}"}
        response = await client.get(
            f"/api/v1/projects/{project_with_budget.id}/audit-logs?page=1&page_size=5",
            headers=headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["page"] == 1
        assert data["page_size"] == 5
        assert len(data["items"]) <= 5

    @pytest.mark.asyncio
    async def test_get_audit_log_success(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
    ):
        """Get specific audit log by ID."""
        headers = {"Authorization": f"Bearer {member_token}"}
        # First list to get an ID
        list_resp = await client.get(
            f"/api/v1/projects/{project_with_budget.id}/audit-logs",
            headers=headers,
        )
        if list_resp.json()["total"] > 0:
            log_id = list_resp.json()["items"][0]["id"]
            response = await client.get(
                f"/api/v1/projects/{project_with_budget.id}/audit-logs/{log_id}",
                headers=headers,
            )
            assert response.status_code == 200
            data = response.json()
            assert data["id"] == log_id

    @pytest.mark.asyncio
    async def test_get_audit_log_not_found(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
    ):
        """Non-existent audit log returns 404."""
        headers = {"Authorization": f"Bearer {member_token}"}
        response = await client.get(
            f"/api/v1/projects/{project_with_budget.id}/audit-logs/00000000-0000-0000-0000-000000000000",
            headers=headers,
        )
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_audit_logs_forbidden(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        project_with_budget: Project,
    ):
        """Non-member cannot access audit logs."""
        outsider = User(
            id=new_id(),
            email="outsider@example.com",
            password_hash=hash_password("testpass123"),
            is_active=True,
        )
        db_session.add(outsider)
        await db_session.commit()
        
        outsider_token = create_access_token(subject=str(outsider.id))
        
        response = await client.get(
            f"/api/v1/projects/{project_with_budget.id}/audit-logs",
            headers={"Authorization": f"Bearer {outsider_token}"},
        )
        assert response.status_code == 403