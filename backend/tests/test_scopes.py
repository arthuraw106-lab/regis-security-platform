"""Tests for project scopes and approval requests."""

import pytest
from datetime import datetime, timedelta
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from regis.db.models import (
    Project,
    ProjectMember,
    ProjectScope,
    ApprovalRequest,
    ScopeStatus,
    ApprovalStatus,
    User,
)
from regis.core.ids import new_id
from regis.core.security import hash_password, create_access_token


def _make_action_hash(suffix: str) -> str:
    """Create a 64-char hex string for action_hash."""
    return "a" * (64 - len(suffix)) + suffix


@pytest.fixture
def scope_data():
    """Sample scope definition."""
    return {
        "name": "chat-completions",
        "description": "Scope for chat completion requests",
        "scope_definition": {
            "model": "gpt-4",
            "max_tokens": 4096,
            "allowed_params": ["temperature", "max_tokens", "top_p"],
        },
        "expires_at": (datetime.utcnow() + timedelta(days=30)).isoformat(),
    }


class TestScopes:
    """Test project scope endpoints."""

    @pytest.mark.asyncio
    async def test_create_scope_success(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        scope_data: dict,
    ):
        """Create a new scope as project owner."""
        response = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/scopes",
            json=scope_data,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == scope_data["name"]
        assert data["status"] == "draft"
        assert data["version"] == 1

    @pytest.mark.asyncio
    async def test_create_scope_duplicate_name(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        scope_data: dict,
    ):
        """Cannot create scope with duplicate name."""
        # Create first scope
        await client.post(
            f"/api/v1/projects/{project_with_budget.id}/scopes",
            json=scope_data,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        # Try to create another with same name
        response = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/scopes",
            json=scope_data,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 409

    @pytest.mark.asyncio
    async def test_create_scope_forbidden(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        db_session: AsyncSession,
        member_token: str,
        scope_data: dict,
    ):
        """Regular member cannot create scopes."""
        # Create a non-owner member
        from regis.core.ids import new_id as nid
        non_owner = User(
            id=nid(),
            email="member@example.com",
            password_hash=hash_password("testpass123"),
            is_active=True,
        )
        db_session.add(non_owner)
        await db_session.flush()
        
        member = ProjectMember(
            id=nid(),
            project_id=project_with_budget.id,
            user_id=non_owner.id,
            role="member",
        )
        db_session.add(member)
        await db_session.commit()
        
        non_owner_token = create_access_token(subject=str(non_owner.id))
        
        response = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/scopes",
            json=scope_data,
            headers={"Authorization": f"Bearer {non_owner_token}"},
        )
        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_list_scopes(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        scope_data: dict,
    ):
        """List scopes with pagination."""
        # Create a scope first
        await client.post(
            f"/api/v1/projects/{project_with_budget.id}/scopes",
            json=scope_data,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        response = await client.get(
            f"/api/v1/projects/{project_with_budget.id}/scopes",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] >= 1
        assert len(data["items"]) >= 1

    @pytest.mark.asyncio
    async def test_list_scopes_filter_by_status(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        scope_data: dict,
    ):
        """Filter scopes by status."""
        # Create a scope
        create_resp = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/scopes",
            json=scope_data,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        scope_id = create_resp.json()["id"]

        # Submit for approval
        await client.post(
            f"/api/v1/projects/{project_with_budget.id}/scopes/{scope_id}/submit",
            headers={"Authorization": f"Bearer {member_token}"},
        )

        # Filter by pending_approval
        response = await client.get(
            f"/api/v1/projects/{project_with_budget.id}/scopes?status=pending_approval",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        for item in data["items"]:
            assert item["status"] == "pending_approval"

    @pytest.mark.asyncio
    async def test_get_scope_success(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        scope_data: dict,
    ):
        """Get a specific scope by ID."""
        create_resp = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/scopes",
            json=scope_data,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        scope_id = create_resp.json()["id"]

        response = await client.get(
            f"/api/v1/projects/{project_with_budget.id}/scopes/{scope_id}",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == scope_id

    @pytest.mark.asyncio
    async def test_get_scope_not_found(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
    ):
        """Non-existent scope returns 404."""
        response = await client.get(
            f"/api/v1/projects/{project_with_budget.id}/scopes/00000000-0000-0000-0000-000000000000",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_update_scope_draft(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        scope_data: dict,
    ):
        """Update a draft scope."""
        create_resp = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/scopes",
            json=scope_data,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        scope_id = create_resp.json()["id"]

        response = await client.patch(
            f"/api/v1/projects/{project_with_budget.id}/scopes/{scope_id}",
            json={"description": "Updated description"},
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["description"] == "Updated description"

    @pytest.mark.asyncio
    async def test_update_scope_not_draft(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        scope_data: dict,
    ):
        """Cannot update non-draft scope."""
        create_resp = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/scopes",
            json=scope_data,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        scope_id = create_resp.json()["id"]

        # Submit for approval (changes status to pending_approval)
        await client.post(
            f"/api/v1/projects/{project_with_budget.id}/scopes/{scope_id}/submit",
            headers={"Authorization": f"Bearer {member_token}"},
        )

        # Try to update
        response = await client.patch(
            f"/api/v1/projects/{project_with_budget.id}/scopes/{scope_id}",
            json={"description": "Updated description"},
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 409

    @pytest.mark.asyncio
    async def test_submit_scope_for_approval(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        scope_data: dict,
    ):
        """Submit draft scope for approval."""
        create_resp = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/scopes",
            json=scope_data,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        scope_id = create_resp.json()["id"]

        response = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/scopes/{scope_id}/submit",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "pending_approval"

    @pytest.mark.asyncio
    async def test_submit_non_draft_scope(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        scope_data: dict,
    ):
        """Cannot submit non-draft scope."""
        create_resp = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/scopes",
            json=scope_data,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        scope_id = create_resp.json()["id"]

        # Submit once
        await client.post(
            f"/api/v1/projects/{project_with_budget.id}/scopes/{scope_id}/submit",
            headers={"Authorization": f"Bearer {member_token}"},
        )

        # Try to submit again
        response = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/scopes/{scope_id}/submit",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 409

    @pytest.mark.asyncio
    async def test_approve_scope(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        scope_data: dict,
    ):
        """Approve a pending scope."""
        create_resp = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/scopes",
            json=scope_data,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        scope_id = create_resp.json()["id"]

        await client.post(
            f"/api/v1/projects/{project_with_budget.id}/scopes/{scope_id}/submit",
            headers={"Authorization": f"Bearer {member_token}"},
        )

        response = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/scopes/{scope_id}/approve",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "approved"
        assert data["approved_at"] is not None

    @pytest.mark.asyncio
    async def test_reject_scope(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        scope_data: dict,
    ):
        """Reject a pending scope."""
        create_resp = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/scopes",
            json=scope_data,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        scope_id = create_resp.json()["id"]

        await client.post(
            f"/api/v1/projects/{project_with_budget.id}/scopes/{scope_id}/submit",
            headers={"Authorization": f"Bearer {member_token}"},
        )

        response = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/scopes/{scope_id}/reject",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "rejected"

    @pytest.mark.asyncio
    async def test_supersede_scope(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        scope_data: dict,
    ):
        """Supersede an approved scope with a new version."""
        create_resp = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/scopes",
            json=scope_data,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        scope_id = create_resp.json()["id"]

        await client.post(
            f"/api/v1/projects/{project_with_budget.id}/scopes/{scope_id}/submit",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        await client.post(
            f"/api/v1/projects/{project_with_budget.id}/scopes/{scope_id}/approve",
            headers={"Authorization": f"Bearer {member_token}"},
        )

        new_scope_data = scope_data.copy()
        new_scope_data["name"] = "chat-completions-v2"
        new_scope_data["scope_definition"] = {"model": "gpt-4", "max_tokens": 8192}

        response = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/scopes/{scope_id}/supersede",
            json=new_scope_data,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["version"] == 2
        assert data["status"] == "draft"

        # Verify old scope is superseded
        get_old = await client.get(
            f"/api/v1/projects/{project_with_budget.id}/scopes/{scope_id}",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert get_old.json()["status"] == "superseded"


class TestApprovalRequests:
    """Test approval request endpoints."""

    @pytest.fixture
    async def approval_data(self, project_with_budget: Project):
        """Sample approval request data."""
        return {
            "title": "Deploy to production",
            "description": "Request to deploy new version to production",
            "action_hash": _make_action_hash("abcdef123456"),
            "policy_ref": "policy-deploy-prod",
            "request_metadata": {"environment": "production"},
            "expires_at": (datetime.utcnow() + timedelta(hours=24)).isoformat(),
        }

    @pytest.mark.asyncio
    async def test_create_approval_request(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        approval_data: dict,
    ):
        """Create a new approval request."""
        response = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/approval-requests",
            json=approval_data,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["title"] == approval_data["title"]
        assert data["status"] == "pending"
        assert data["action_hash"] == approval_data["action_hash"]

    @pytest.mark.asyncio
    async def test_create_approval_request_with_scope(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        approval_data: dict,
        scope_data: dict,
    ):
        """Create approval request linked to a scope."""
        # Create a scope first
        scope_resp = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/scopes",
            json=scope_data,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        scope_id = scope_resp.json()["id"]

        approval_data["scope_id"] = scope_id
        approval_data["action_hash"] = _make_action_hash("scope123456")
        response = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/approval-requests",
            json=approval_data,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["scope_id"] == scope_id

    @pytest.mark.asyncio
    async def test_create_approval_request_invalid_scope(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        approval_data: dict,
    ):
        """Cannot create approval request with non-existent scope."""
        approval_data["scope_id"] = "00000000-0000-0000-0000-000000000000"
        response = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/approval-requests",
            json=approval_data,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_list_approval_requests(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        approval_data: dict,
    ):
        """List approval requests with pagination."""
        await client.post(
            f"/api/v1/projects/{project_with_budget.id}/approval-requests",
            json=approval_data,
            headers={"Authorization": f"Bearer {member_token}"},
        )

        response = await client.get(
            f"/api/v1/projects/{project_with_budget.id}/approval-requests",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] >= 1

    @pytest.mark.asyncio
    async def test_list_approval_requests_filter_by_status(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        approval_data: dict,
    ):
        """Filter approval requests by status."""
        create_resp = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/approval-requests",
            json=approval_data,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        request_id = create_resp.json()["id"]

        response = await client.get(
            f"/api/v1/projects/{project_with_budget.id}/approval-requests?status=pending",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        for item in data["items"]:
            assert item["status"] == "pending"

    @pytest.mark.asyncio
    async def test_get_approval_request(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        approval_data: dict,
    ):
        """Get a specific approval request."""
        create_resp = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/approval-requests",
            json=approval_data,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        request_id = create_resp.json()["id"]

        response = await client.get(
            f"/api/v1/projects/{project_with_budget.id}/approval-requests/{request_id}",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == request_id

    @pytest.mark.asyncio
    async def test_update_approval_request_by_requester(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        approval_data: dict,
    ):
        """Requester can update their pending request."""
        create_resp = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/approval-requests",
            json=approval_data,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        request_id = create_resp.json()["id"]

        response = await client.patch(
            f"/api/v1/projects/{project_with_budget.id}/approval-requests/{request_id}",
            json={"description": "Updated description"},
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["description"] == "Updated description"

    @pytest.mark.asyncio
    async def test_update_approval_request_not_requester(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        db_session: AsyncSession,
        member_token: str,
        approval_data: dict,
    ):
        """Only requester can update their request."""
        create_resp = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/approval-requests",
            json=approval_data,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        request_id = create_resp.json()["id"]

        # Create another user
        from regis.core.ids import new_id as nid
        other_user = User(
            id=nid(),
            email="other@example.com",
            password_hash=hash_password("testpass123"),
            is_active=True,
        )
        db_session.add(other_user)
        await db_session.flush()
        
        member = ProjectMember(
            id=nid(),
            project_id=project_with_budget.id,
            user_id=other_user.id,
            role="admin",
        )
        db_session.add(member)
        await db_session.commit()
        
        other_token = create_access_token(subject=str(other_user.id))

        response = await client.patch(
            f"/api/v1/projects/{project_with_budget.id}/approval-requests/{request_id}",
            json={"description": "Updated description"},
            headers={"Authorization": f"Bearer {other_token}"},
        )
        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_update_approval_request_not_pending(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        approval_data: dict,
    ):
        """Cannot update non-pending request."""
        create_resp = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/approval-requests",
            json=approval_data,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        request_id = create_resp.json()["id"]

        # Approve it first
        await client.post(
            f"/api/v1/projects/{project_with_budget.id}/approval-requests/{request_id}/approve",
            headers={"Authorization": f"Bearer {member_token}"},
        )

        # Try to update
        response = await client.patch(
            f"/api/v1/projects/{project_with_budget.id}/approval-requests/{request_id}",
            json={"description": "Updated description"},
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 409

    @pytest.mark.asyncio
    async def test_approve_approval_request(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        approval_data: dict,
    ):
        """Project admin/owner can approve request."""
        create_resp = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/approval-requests",
            json=approval_data,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        request_id = create_resp.json()["id"]

        response = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/approval-requests/{request_id}/approve",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "approved"
        assert data["approved_by"] is not None
        assert data["decided_at"] is not None

    @pytest.mark.asyncio
    async def test_approve_approval_request_forbidden(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        db_session: AsyncSession,
        member_token: str,
        approval_data: dict,
    ):
        """Regular member cannot approve requests."""
        create_resp = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/approval-requests",
            json=approval_data,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        request_id = create_resp.json()["id"]

        # Create a non-owner member
        from regis.core.ids import new_id as nid
        non_owner = User(
            id=nid(),
            email="member2@example.com",
            password_hash=hash_password("testpass123"),
            is_active=True,
        )
        db_session.add(non_owner)
        await db_session.flush()
        
        member = ProjectMember(
            id=nid(),
            project_id=project_with_budget.id,
            user_id=non_owner.id,
            role="member",
        )
        db_session.add(member)
        await db_session.commit()
        
        non_owner_token = create_access_token(subject=str(non_owner.id))

        response = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/approval-requests/{request_id}/approve",
            headers={"Authorization": f"Bearer {non_owner_token}"},
        )
        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_reject_approval_request(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        approval_data: dict,
    ):
        """Project admin/owner can reject request."""
        create_resp = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/approval-requests",
            json=approval_data,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        request_id = create_resp.json()["id"]

        response = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/approval-requests/{request_id}/reject",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "rejected"

    @pytest.mark.asyncio
    async def test_consume_approval_request(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        approval_data: dict,
    ):
        """Mark approved request as consumed."""
        create_resp = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/approval-requests",
            json=approval_data,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        request_id = create_resp.json()["id"]

        await client.post(
            f"/api/v1/projects/{project_with_budget.id}/approval-requests/{request_id}/approve",
            headers={"Authorization": f"Bearer {member_token}"},
        )

        response = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/approval-requests/{request_id}/consume",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "consumed"
        assert data["consumed_at"] is not None

    @pytest.mark.asyncio
    async def test_consume_non_approved_request(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        approval_data: dict,
    ):
        """Cannot consume non-approved request."""
        create_resp = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/approval-requests",
            json=approval_data,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        request_id = create_resp.json()["id"]

        response = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/approval-requests/{request_id}/consume",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 409

    @pytest.mark.asyncio
    async def test_supersede_approval_request(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
        approval_data: dict,
    ):
        """Supersede a completed approval request."""
        create_resp = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/approval-requests",
            json=approval_data,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        request_id = create_resp.json()["id"]

        await client.post(
            f"/api/v1/projects/{project_with_budget.id}/approval-requests/{request_id}/approve",
            headers={"Authorization": f"Bearer {member_token}"},
        )

        new_approval_data = approval_data.copy()
        new_approval_data["title"] = "Deploy to production v2"
        new_approval_data["action_hash"] = _make_action_hash("fedcba654321")

        response = await client.post(
            f"/api/v1/projects/{project_with_budget.id}/approval-requests/{request_id}/supersede",
            json=new_approval_data,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["title"] == new_approval_data["title"]
        assert data["status"] == "pending"

        # Verify old request is superseded
        get_old = await client.get(
            f"/api/v1/projects/{project_with_budget.id}/approval-requests/{request_id}",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert get_old.json()["status"] == "superseded"


class TestAuditVerification:
    """Test audit verification endpoints."""

    @pytest.mark.asyncio
    async def test_create_audit_verification(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
    ):
        """Create an audit verification job."""
        response = await client.post(
            "/api/v1/audit/verifications",
            json={"project_id": project_with_budget.id, "verification_type": "full"},
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 201
        data = response.json()
        assert "id" in data
        assert data["status"] == "pending"

    @pytest.mark.asyncio
    async def test_list_audit_verifications(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
    ):
        """List audit verification jobs."""
        await client.post(
            "/api/v1/audit/verifications",
            json={"project_id": project_with_budget.id, "verification_type": "full"},
            headers={"Authorization": f"Bearer {member_token}"},
        )

        response = await client.get(
            "/api/v1/audit/verifications",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] >= 1

    @pytest.mark.asyncio
    async def test_get_audit_verification(
        self,
        client: AsyncClient,
        project_with_budget: Project,
        member_token: str,
    ):
        """Get a specific audit verification job."""
        create_resp = await client.post(
            "/api/v1/audit/verifications",
            json={"project_id": project_with_budget.id, "verification_type": "full"},
            headers={"Authorization": f"Bearer {member_token}"},
        )
        verification_id = create_resp.json()["id"]

        response = await client.get(
            f"/api/v1/audit/verifications/{verification_id}",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == verification_id