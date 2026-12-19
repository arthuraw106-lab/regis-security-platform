"""Tests for Skills API."""

from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from regis.db.models import Project, Skill, SkillCategory, SkillStatus, User


class TestSkillsSync:
    """Tests for skills sync endpoint."""

    async def test_sync_skills_success(
        self, client: AsyncClient, test_project: Project, member_token: str
    ):
        """Test syncing first-party skills."""
        response = await client.post(
            f"/api/v1/projects/{test_project.id}/skills/sync",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["synced"] >= 9  # At least the 9 first-party skills
        assert len(data["skills"]) >= 9

    async def test_sync_skills_requires_auth(
        self, client: AsyncClient, test_project: Project
    ):
        """Test sync requires authentication."""
        response = await client.post(f"/api/v1/projects/{test_project.id}/skills/sync")
        assert response.status_code == 401


class TestSkillCRUD:
    """Tests for skill CRUD operations."""

    async def test_create_skill_success(
        self, client: AsyncClient, test_project: Project, member_token: str
    ):
        """Test creating a skill."""
        payload = {
            "name": "test.skill",
            "version": "1.0.0",
            "category": "custom",
            "description": "Test skill",
            "manifest": {
                "name": "test.skill",
                "version": "1.0.0",
                "category": "custom",
                "description": "Test skill",
                "parameters": {"type": "object", "properties": {}},
                "returns": {"type": "object", "properties": {}},
                "examples": [],
                "requires_approval": False,
                "scope_definition": {},
                "allowed_tools": [],
                "max_duration_ms": 300000,
                "max_tokens": 4096,
                "budget_usd": 1.0,
            },
        }
        response = await client.post(
            f"/api/v1/projects/{test_project.id}/skills",
            json=payload,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "test.skill"
        assert data["version"] == "1.0.0"
        assert data["status"] == "draft"

    async def test_create_skill_duplicate_fails(
        self, client: AsyncClient, test_project: Project, member_token: str
    ):
        """Test duplicate skill creation fails."""
        payload = {
            "name": "test.dup",
            "version": "1.0.0",
            "category": "custom",
            "description": "Test skill",
            "manifest": {
                "name": "test.dup",
                "version": "1.0.0",
                "category": "custom",
                "description": "Test skill",
                "parameters": {"type": "object", "properties": {}},
                "returns": {"type": "object", "properties": {}},
                "examples": [],
                "requires_approval": False,
                "scope_definition": {},
                "allowed_tools": [],
                "max_duration_ms": 300000,
                "max_tokens": 4096,
                "budget_usd": 1.0,
            },
        }
        # Create first
        await client.post(
            f"/api/v1/projects/{test_project.id}/skills",
            json=payload,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        # Create duplicate
        response = await client.post(
            f"/api/v1/projects/{test_project.id}/skills",
            json=payload,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 409

    async def test_list_skills(
        self, client: AsyncClient, test_project: Project, member_token: str
    ):
        """Test listing skills."""
        # Create a skill first
        payload = {
            "name": "test.list",
            "version": "1.0.0",
            "category": "custom",
            "description": "Test skill",
            "manifest": {
                "name": "test.list",
                "version": "1.0.0",
                "category": "custom",
                "description": "Test skill",
                "parameters": {"type": "object", "properties": {}},
                "returns": {"type": "object", "properties": {}},
                "examples": [],
                "requires_approval": False,
                "scope_definition": {},
                "allowed_tools": [],
                "max_duration_ms": 300000,
                "max_tokens": 4096,
                "budget_usd": 1.0,
            },
        }
        await client.post(
            f"/api/v1/projects/{test_project.id}/skills",
            json=payload,
            headers={"Authorization": f"Bearer {member_token}"},
        )

        response = await client.get(
            f"/api/v1/projects/{test_project.id}/skills",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] >= 1
        assert len(data["items"]) >= 1

    async def test_list_skills_filter_by_category(
        self, client: AsyncClient, test_project: Project, member_token: str
    ):
        """Test listing skills filtered by category."""
        response = await client.get(
            f"/api/v1/projects/{test_project.id}/skills?category=repo",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        for item in data["items"]:
            assert item["category"] == "REPO"

    async def test_list_skills_filter_by_status(
        self, client: AsyncClient, test_project: Project, member_token: str
    ):
        """Test listing skills filtered by status."""
        response = await client.get(
            f"/api/v1/projects/{test_project.id}/skills?status=draft",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        for item in data["items"]:
            assert item["status"] == "draft"

    async def test_list_skills_pagination(
        self, client: AsyncClient, test_project: Project, member_token: str
    ):
        """Test pagination."""
        response = await client.get(
            f"/api/v1/projects/{test_project.id}/skills?page=1&page_size=5",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["page"] == 1
        assert data["page_size"] == 5
        assert len(data["items"]) <= 5

    async def test_get_skill_success(
        self, client: AsyncClient, test_project: Project, member_token: str
    ):
        """Test getting a skill by ID."""
        # Create skill first
        payload = {
            "name": "test.get",
            "version": "1.0.0",
            "category": "custom",
            "description": "Test skill",
            "manifest": {
                "name": "test.get",
                "version": "1.0.0",
                "category": "custom",
                "description": "Test skill",
                "parameters": {"type": "object", "properties": {}},
                "returns": {"type": "object", "properties": {}},
                "examples": [],
                "requires_approval": False,
                "scope_definition": {},
                "allowed_tools": [],
                "max_duration_ms": 300000,
                "max_tokens": 4096,
                "budget_usd": 1.0,
            },
        }
        create_resp = await client.post(
            f"/api/v1/projects/{test_project.id}/skills",
            json=payload,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        skill_id = create_resp.json()["id"]

        response = await client.get(
            f"/api/v1/projects/{test_project.id}/skills/{skill_id}",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == skill_id
        assert data["name"] == "test.get"

    async def test_get_skill_not_found(
        self, client: AsyncClient, test_project: Project, member_token: str
    ):
        """Test getting non-existent skill."""
        response = await client.get(
            f"/api/v1/projects/{test_project.id}/skills/00000000-0000-0000-0000-000000000000",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 404

    async def test_update_skill_draft_only(
        self, client: AsyncClient, test_project: Project, member_token: str
    ):
        """Test updating only DRAFT skills."""
        # Create and approve a skill
        payload = {
            "name": "test.update",
            "version": "1.0.0",
            "category": "custom",
            "description": "Test skill",
            "manifest": {
                "name": "test.update",
                "version": "1.0.0",
                "category": "custom",
                "description": "Test skill",
                "parameters": {"type": "object", "properties": {}},
                "returns": {"type": "object", "properties": {}},
                "examples": [],
                "requires_approval": False,
                "scope_definition": {},
                "allowed_tools": [],
                "max_duration_ms": 300000,
                "max_tokens": 4096,
                "budget_usd": 1.0,
            },
        }
        create_resp = await client.post(
            f"/api/v1/projects/{test_project.id}/skills",
            json=payload,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        skill_id = create_resp.json()["id"]

        # Approve it first
        await client.post(
            f"/api/v1/projects/{test_project.id}/skills/{skill_id}/approval",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        await client.post(
            f"/api/v1/projects/{test_project.id}/skills/{skill_id}/approval/decide",
            json={"action": "approve"},
            headers={"Authorization": f"Bearer {member_token}"},
        )

        # Try to update - should fail
        response = await client.patch(
            f"/api/v1/projects/{test_project.id}/skills/{skill_id}",
            json={"description": "Updated"},
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 400

    async def test_update_skill_success(
        self, client: AsyncClient, test_project: Project, member_token: str
    ):
        """Test updating a DRAFT skill."""
        payload = {
            "name": "test.update2",
            "version": "1.0.0",
            "category": "custom",
            "description": "Test skill",
            "manifest": {
                "name": "test.update2",
                "version": "1.0.0",
                "category": "custom",
                "description": "Test skill",
                "parameters": {"type": "object", "properties": {}},
                "returns": {"type": "object", "properties": {}},
                "examples": [],
                "requires_approval": False,
                "scope_definition": {},
                "allowed_tools": [],
                "max_duration_ms": 300000,
                "max_tokens": 4096,
                "budget_usd": 1.0,
            },
        }
        create_resp = await client.post(
            f"/api/v1/projects/{test_project.id}/skills",
            json=payload,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        skill_id = create_resp.json()["id"]

        response = await client.patch(
            f"/api/v1/projects/{test_project.id}/skills/{skill_id}",
            json={"description": "Updated description"},
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        assert response.json()["description"] == "Updated description"

    async def test_delete_skill_draft_only(
        self, client: AsyncClient, test_project: Project, member_token: str
    ):
        """Test deleting only DRAFT or REJECTED skills."""
        # Create and approve a skill
        payload = {
            "name": "test.delete",
            "version": "1.0.0",
            "category": "custom",
            "description": "Test skill",
            "manifest": {
                "name": "test.delete",
                "version": "1.0.0",
                "category": "custom",
                "description": "Test skill",
                "parameters": {"type": "object", "properties": {}},
                "returns": {"type": "object", "properties": {}},
                "examples": [],
                "requires_approval": False,
                "scope_definition": {},
                "allowed_tools": [],
                "max_duration_ms": 300000,
                "max_tokens": 4096,
                "budget_usd": 1.0,
            },
        }
        create_resp = await client.post(
            f"/api/v1/projects/{test_project.id}/skills",
            json=payload,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        skill_id = create_resp.json()["id"]

        # Approve it first
        await client.post(
            f"/api/v1/projects/{test_project.id}/skills/{skill_id}/approval",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        await client.post(
            f"/api/v1/projects/{test_project.id}/skills/{skill_id}/approval/decide",
            json={"action": "approve"},
            headers={"Authorization": f"Bearer {member_token}"},
        )

        # Try to delete - should fail
        response = await client.delete(
            f"/api/v1/projects/{test_project.id}/skills/{skill_id}",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 400


class TestSkillApproval:
    """Tests for skill approval workflow."""

    async def test_request_approval_success(
        self, client: AsyncClient, test_project: Project, member_token: str
    ):
        """Test requesting approval for a DRAFT skill."""
        payload = {
            "name": "test.approve",
            "version": "1.0.0",
            "category": "custom",
            "description": "Test skill",
            "manifest": {
                "name": "test.approve",
                "version": "1.0.0",
                "category": "custom",
                "description": "Test skill",
                "parameters": {"type": "object", "properties": {}},
                "returns": {"type": "object", "properties": {}},
                "examples": [],
                "requires_approval": False,
                "scope_definition": {},
                "allowed_tools": [],
                "max_duration_ms": 300000,
                "max_tokens": 4096,
                "budget_usd": 1.0,
            },
        }
        create_resp = await client.post(
            f"/api/v1/projects/{test_project.id}/skills",
            json=payload,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        skill_id = create_resp.json()["id"]

        response = await client.post(
            f"/api/v1/projects/{test_project.id}/skills/{skill_id}/approval",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        assert response.json()["status"] == "pending_approval"

    async def test_approve_skill_success(
        self, client: AsyncClient, test_project: Project, member_token: str
    ):
        """Test approving a skill."""
        payload = {
            "name": "test.approve2",
            "version": "1.0.0",
            "category": "custom",
            "description": "Test skill",
            "manifest": {
                "name": "test.approve2",
                "version": "1.0.0",
                "category": "custom",
                "description": "Test skill",
                "parameters": {"type": "object", "properties": {}},
                "returns": {"type": "object", "properties": {}},
                "examples": [],
                "requires_approval": False,
                "scope_definition": {},
                "allowed_tools": [],
                "max_duration_ms": 300000,
                "max_tokens": 4096,
                "budget_usd": 1.0,
            },
        }
        create_resp = await client.post(
            f"/api/v1/projects/{test_project.id}/skills",
            json=payload,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        skill_id = create_resp.json()["id"]

        # Request approval
        await client.post(
            f"/api/v1/projects/{test_project.id}/skills/{skill_id}/approval",
            headers={"Authorization": f"Bearer {member_token}"},
        )

        # Approve
        response = await client.post(
            f"/api/v1/projects/{test_project.id}/skills/{skill_id}/approval/decide",
            json={"action": "approve"},
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        assert response.json()["status"] == "approved"
        assert response.json()["approved_at"] is not None

    async def test_reject_skill(
        self, client: AsyncClient, test_project: Project, member_token: str
    ):
        """Test rejecting a skill."""
        payload = {
            "name": "test.reject",
            "version": "1.0.0",
            "category": "custom",
            "description": "Test skill",
            "manifest": {
                "name": "test.reject",
                "version": "1.0.0",
                "category": "custom",
                "description": "Test skill",
                "parameters": {"type": "object", "properties": {}},
                "returns": {"type": "object", "properties": {}},
                "examples": [],
                "requires_approval": False,
                "scope_definition": {},
                "allowed_tools": [],
                "max_duration_ms": 300000,
                "max_tokens": 4096,
                "budget_usd": 1.0,
            },
        }
        create_resp = await client.post(
            f"/api/v1/projects/{test_project.id}/skills",
            json=payload,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        skill_id = create_resp.json()["id"]

        await client.post(
            f"/api/v1/projects/{test_project.id}/skills/{skill_id}/approval",
            headers={"Authorization": f"Bearer {member_token}"},
        )

        response = await client.post(
            f"/api/v1/projects/{test_project.id}/skills/{skill_id}/approval/decide",
            json={"action": "reject"},
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        assert response.json()["status"] == "rejected"

    async def test_deprecate_skill(
        self, client: AsyncClient, test_project: Project, member_token: str
    ):
        """Test deprecating an approved skill."""
        payload = {
            "name": "test.deprecate",
            "version": "1.0.0",
            "category": "custom",
            "description": "Test skill",
            "manifest": {
                "name": "test.deprecate",
                "version": "1.0.0",
                "category": "custom",
                "description": "Test skill",
                "parameters": {"type": "object", "properties": {}},
                "returns": {"type": "object", "properties": {}},
                "examples": [],
                "requires_approval": False,
                "scope_definition": {},
                "allowed_tools": [],
                "max_duration_ms": 300000,
                "max_tokens": 4096,
                "budget_usd": 1.0,
            },
        }
        create_resp = await client.post(
            f"/api/v1/projects/{test_project.id}/skills",
            json=payload,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        skill_id = create_resp.json()["id"]

        await client.post(
            f"/api/v1/projects/{test_project.id}/skills/{skill_id}/approval",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        await client.post(
            f"/api/v1/projects/{test_project.id}/skills/{skill_id}/approval/decide",
            json={"action": "approve"},
            headers={"Authorization": f"Bearer {member_token}"},
        )

        response = await client.post(
            f"/api/v1/projects/{test_project.id}/skills/{skill_id}/approval/decide",
            json={"action": "deprecate", "reason": "Replaced by v2"},
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        assert response.json()["status"] == "deprecated"
        assert response.json()["deprecation_reason"] == "Replaced by v2"


class TestRegistryEndpoints:
    """Tests for registry discovery endpoints."""

    async def test_list_registry_skills(
        self, client: AsyncClient, test_project: Project, member_token: str
    ):
        """Test listing registered skill executors."""
        response = await client.get(
            f"/api/v1/projects/{test_project.id}/skills/registry/list",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 9  # At least 9 first-party skills
        assert "repo.read" in data
        assert "repo.write" in data

    async def test_get_registry_manifest(
        self, client: AsyncClient, test_project: Project, member_token: str
    ):
        """Test getting skill manifest from registry."""
        response = await client.get(
            f"/api/v1/projects/{test_project.id}/skills/registry/repo.read/manifest",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "repo.read"
        assert "parameters" in data

    async def test_get_registry_manifest_not_found(
        self, client: AsyncClient, test_project: Project, member_token: str
    ):
        """Test getting non-existent skill manifest."""
        response = await client.get(
            f"/api/v1/projects/{test_project.id}/skills/registry/nonexistent/manifest",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 404


class TestSkillIsolation:
    """Tests for cross-project skill isolation."""

    async def test_skills_isolated_by_project(
        self, client: AsyncClient, test_project: Project, member_token: str,
        test_user: User, db_session: AsyncSession
    ):
        """Test skills are isolated by project."""
        # Create a second project with a different user
        from regis.core.ids import new_id
        other_user = User(
            id=new_id(),
            email="other@example.com",
            password_hash="hash",
            full_name="Other User",
            is_active=True,
            is_superuser=False,
        )
        db_session.add(other_user)
        await db_session.commit()
        await db_session.refresh(other_user)

        other_project = Project(
            id=new_id(),
            name="Other Project",
            slug="other-project",
            description="Other project",
            owner_id=other_user.id,
        )
        db_session.add(other_project)
        await db_session.commit()
        await db_session.refresh(other_project)

        from regis.db.models import ProjectMember
        other_member = ProjectMember(
            id=new_id(),
            project_id=other_project.id,
            user_id=other_user.id,
            role="owner",
        )
        db_session.add(other_member)
        await db_session.commit()

        from regis.core.security import create_access_token
        other_token = create_access_token(subject=other_user.id)

        # Create skill in project 1
        payload = {
            "name": "test.isolated",
            "version": "1.0.0",
            "category": "custom",
            "description": "Test skill",
            "manifest": {
                "name": "test.isolated",
                "version": "1.0.0",
                "category": "custom",
                "description": "Test skill",
                "parameters": {"type": "object", "properties": {}},
                "returns": {"type": "object", "properties": {}},
                "examples": [],
                "requires_approval": False,
                "scope_definition": {},
                "allowed_tools": [],
                "max_duration_ms": 300000,
                "max_tokens": 4096,
                "budget_usd": 1.0,
            },
        }
        await client.post(
            f"/api/v1/projects/{test_project.id}/skills",
            json=payload,
            headers={"Authorization": f"Bearer {member_token}"},
        )

        # Try to access from project 2
        response = await client.get(
            f"/api/v1/projects/{other_project.id}/skills",
            headers={"Authorization": f"Bearer {other_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        # Should not see project 1's skill
        for item in data["items"]:
            assert item["name"] != "test.isolated"