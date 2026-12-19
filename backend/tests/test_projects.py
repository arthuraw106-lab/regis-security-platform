"""Tests for projects CRUD (Phase 1)."""

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from regis.db.models import Project, ProjectMember, User
from regis.core.ids import new_id
from regis.core.security import hash_password, create_access_token


class TestProjectCreation:
    """Test project creation endpoint."""

    @pytest.mark.asyncio
    async def test_create_project_success(
        self,
        client: AsyncClient,
        member_token: str,
    ):
        """Authenticated user can create project."""
        response = await client.post(
            "/api/v1/projects",
            json={"name": "New Project", "slug": "new-project", "description": "Test project"},
            headers={"Authorization": f"Bearer {member_token}"},
        )
        print(f"Response status: {response.status_code}")
        print(f"Response body: {response.text}")
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "New Project"
        assert data["description"] == "Test project"
        assert "id" in data
        assert "slug" in data
        assert data["owner_id"] is not None

    @pytest.mark.asyncio
    async def test_create_project_slug_provided(
        self,
        client: AsyncClient,
        member_token: str,
    ):
        """Project creation uses provided slug."""
        response = await client.post(
            "/api/v1/projects",
            json={"name": "My Awesome Project", "slug": "my-awesome-project"},
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["slug"] == "my-awesome-project"

    @pytest.mark.asyncio
    async def test_create_project_unauthorized(
        self,
        client: AsyncClient,
    ):
        """Unauthenticated request returns 401."""
        response = await client.post(
            "/api/v1/projects",
            json={"name": "Test Project", "slug": "test-project"},
        )
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_create_project_duplicate_slug(
        self,
        client: AsyncClient,
        member_token: str,
        test_project: Project,
    ):
        """Duplicate project slug returns 400."""
        response = await client.post(
            "/api/v1/projects",
            json={"name": "Another Project", "slug": test_project.slug},
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 400
        assert "already" in response.json()["detail"].lower()


class TestProjectListing:
    """Test project listing endpoint."""

    @pytest.mark.asyncio
    async def test_list_projects_as_owner(
        self,
        client: AsyncClient,
        member_token: str,
        test_project: Project,
    ):
        """Owner sees their projects."""
        response = await client.get(
            "/api/v1/projects",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        assert data["total"] >= 1
        project_names = [p["name"] for p in data["items"]]
        assert test_project.name in project_names

    @pytest.mark.asyncio
    async def test_list_projects_as_member(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_project: Project,
        test_user: User,
    ):
        """Project member sees the project."""
        # Create another user and add as member
        other_user = User(
            id=new_id(),
            email="member@example.com",
            password_hash=hash_password("testpass123"),
            is_active=True,
        )
        db_session.add(other_user)
        await db_session.commit()
        
        member = ProjectMember(
            id=new_id(),
            project_id=test_project.id,
            user_id=other_user.id,
            role="member",
        )
        db_session.add(member)
        await db_session.commit()
        
        # Login as member
        member_token = create_access_token(subject=str(other_user.id))
        
        response = await client.get(
            "/api/v1/projects",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        project_names = [p["name"] for p in data["items"]]
        assert test_project.name in project_names

    @pytest.mark.asyncio
    async def test_list_projects_pagination(
        self,
        client: AsyncClient,
        member_token: str,
    ):
        """Pagination works correctly."""
        response = await client.get(
            "/api/v1/projects?page=1&page_size=5",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["page"] == 1
        assert data["page_size"] == 5
        assert "items" in data
        assert "total" in data


class TestProjectDetail:
    """Test project detail endpoint."""

    @pytest.mark.asyncio
    async def test_get_project_success(
        self,
        client: AsyncClient,
        member_token: str,
        test_project: Project,
    ):
        """Owner can get project details."""
        response = await client.get(
            f"/api/v1/projects/{test_project.id}",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == str(test_project.id)
        assert data["name"] == test_project.name
        assert data["slug"] == test_project.slug

    @pytest.mark.asyncio
    async def test_get_project_not_found(
        self,
        client: AsyncClient,
        member_token: str,
    ):
        """Non-existent project returns 404."""
        response = await client.get(
            "/api/v1/projects/00000000-0000-0000-0000-000000000000",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_get_project_forbidden(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_project: Project,
    ):
        """Non-member cannot access project (403)."""
        # Create a real user who is not a member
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
            f"/api/v1/projects/{test_project.id}",
            headers={"Authorization": f"Bearer {outsider_token}"},
        )
        assert response.status_code == 403


class TestProjectUpdate:
    """Test project update endpoint."""

    @pytest.mark.asyncio
    async def test_update_project_as_owner(
        self,
        client: AsyncClient,
        member_token: str,
        test_project: Project,
    ):
        """Owner can update project."""
        response = await client.patch(
            f"/api/v1/projects/{test_project.id}",
            json={"name": "Updated Name", "description": "Updated description"},
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Updated Name"
        assert data["description"] == "Updated description"

    @pytest.mark.asyncio
    async def test_update_project_as_member_forbidden(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_project: Project,
        test_user: User,
    ):
        """Member cannot update project."""
        other_user = User(
            id=new_id(),
            email="member2@example.com",
            password_hash=hash_password("testpass123"),
            is_active=True,
        )
        db_session.add(other_user)
        await db_session.commit()
        
        member = ProjectMember(
            id=new_id(),
            project_id=test_project.id,
            user_id=other_user.id,
            role="member",
        )
        db_session.add(member)
        await db_session.commit()
        
        member_token = create_access_token(subject=str(other_user.id))
        
        response = await client.patch(
            f"/api/v1/projects/{test_project.id}",
            json={"name": "Hacked Name"},
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 403


class TestProjectDelete:
    """Test project delete endpoint."""

    @pytest.mark.asyncio
    async def test_delete_project_as_owner(
        self,
        client: AsyncClient,
        member_token: str,
        db_session: AsyncSession,
        test_user: User,
    ):
        """Owner can delete project."""
        project = Project(
            id=new_id(),
            name="To Delete",
            slug="to-delete",
            owner_id=test_user.id,
        )
        db_session.add(project)
        await db_session.commit()
        
        response = await client.delete(
            f"/api/v1/projects/{project.id}",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 204
        
        # Verify deleted
        result = await db_session.execute(select(Project).where(Project.id == project.id))
        assert result.scalar_one_or_none() is None

    @pytest.mark.asyncio
    async def test_delete_project_as_member_forbidden(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_project: Project,
        test_user: User,
    ):
        """Member cannot delete project."""
        other_user = User(
            id=new_id(),
            email="member3@example.com",
            password_hash=hash_password("testpass123"),
            is_active=True,
        )
        db_session.add(other_user)
        await db_session.commit()
        
        member = ProjectMember(
            id=new_id(),
            project_id=test_project.id,
            user_id=other_user.id,
            role="member",
        )
        db_session.add(member)
        await db_session.commit()
        
        member_token = create_access_token(subject=str(other_user.id))
        
        response = await client.delete(
            f"/api/v1/projects/{test_project.id}",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 403