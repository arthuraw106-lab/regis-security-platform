"""Tests for API Keys CRUD (Phase 1 - Item 1)."""

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from regis.db.models import ApiKey, Project, ProjectMember, User
from regis.core.ids import new_id
from regis.core.security import hash_password, create_access_token


class TestAPIKeyCreation:
    """Test API key creation endpoint."""

    @pytest.mark.asyncio
    async def test_create_api_key_success(
        self,
        client: AsyncClient,
        member_token: str,
        test_project: Project,
    ):
        """Project owner can create API key."""
        response = await client.post(
            f"/api/v1/projects/{test_project.id}/api-keys",
            json={"name": "Test Key", "scopes": {"chat": "write"}, "expires_at": None},
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "Test Key"
        assert data["scopes"] == {"chat": "write"}
        assert data["is_active"] is True
        assert "key" in data  # Raw key returned only once
        assert "prefix" in data
        assert data["prefix"] == data["key"][:8]

    @pytest.mark.asyncio
    async def test_create_api_key_with_expiry(
        self,
        client: AsyncClient,
        member_token: str,
        test_project: Project,
    ):
        """Create API key with expiry date."""
        from datetime import datetime, timedelta, timezone
        
        expires_at = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()
        response = await client.post(
            f"/api/v1/projects/{test_project.id}/api-keys",
            json={"name": "Expiring Key", "expires_at": expires_at},
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["expires_at"] is not None

    @pytest.mark.asyncio
    async def test_create_api_key_unauthorized(
        self,
        client: AsyncClient,
        test_project: Project,
    ):
        """Unauthenticated request returns 401."""
        response = await client.post(
            f"/api/v1/projects/{test_project.id}/api-keys",
            json={"name": "Test Key"},
        )
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_create_api_key_forbidden(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_project: Project,
    ):
        """Non-member cannot create API key."""
        outsider = User(
            id=new_id(),
            email="outsider@example.com",
            password_hash=hash_password("testpass123"),
            is_active=True,
        )
        db_session.add(outsider)
        await db_session.commit()
        
        outsider_token = create_access_token(subject=str(outsider.id))
        
        response = await client.post(
            f"/api/v1/projects/{test_project.id}/api-keys",
            json={"name": "Test Key"},
            headers={"Authorization": f"Bearer {outsider_token}"},
        )
        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_create_api_key_project_not_found(
        self,
        client: AsyncClient,
        member_token: str,
    ):
        """Non-existent project returns 404."""
        response = await client.post(
            "/api/v1/projects/00000000-0000-0000-0000-000000000000/api-keys",
            json={"name": "Test Key"},
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 404


class TestAPIKeyListing:
    """Test API key listing endpoint."""

    @pytest.mark.asyncio
    async def test_list_api_keys_as_owner(
        self,
        client: AsyncClient,
        member_token: str,
        test_project: Project,
    ):
        """Owner sees their API keys."""
        # Create a few keys first
        for i in range(3):
            await client.post(
                f"/api/v1/projects/{test_project.id}/api-keys",
                json={"name": f"Key {i}"},
                headers={"Authorization": f"Bearer {member_token}"},
            )
        
        response = await client.get(
            f"/api/v1/projects/{test_project.id}/api-keys",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] >= 3
        assert len(data["items"]) >= 3
        # Raw key should NOT be in list response
        for item in data["items"]:
            assert "key" not in item

    @pytest.mark.asyncio
    async def test_list_api_keys_pagination(
        self,
        client: AsyncClient,
        member_token: str,
        test_project: Project,
    ):
        """Pagination works correctly."""
        response = await client.get(
            f"/api/v1/projects/{test_project.id}/api-keys?page=1&page_size=2",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["page"] == 1
        assert data["page_size"] == 2
        assert len(data["items"]) <= 2

    @pytest.mark.asyncio
    async def test_list_api_keys_as_member(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_project: Project,
        test_user: User,
    ):
        """Project member can list API keys."""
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
        
        member_token = create_access_token(subject=str(other_user.id))
        
        response = await client.get(
            f"/api/v1/projects/{test_project.id}/api-keys",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200


class TestAPIKeyDetail:
    """Test API key detail endpoint."""

    @pytest.mark.asyncio
    async def test_get_api_key_success(
        self,
        client: AsyncClient,
        member_token: str,
        test_project: Project,
    ):
        """Owner can get API key details."""
        # Create a key first
        create_resp = await client.post(
            f"/api/v1/projects/{test_project.id}/api-keys",
            json={"name": "Detail Key"},
            headers={"Authorization": f"Bearer {member_token}"},
        )
        key_id = create_resp.json()["id"]
        
        response = await client.get(
            f"/api/v1/projects/{test_project.id}/api-keys/{key_id}",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == key_id
        assert data["name"] == "Detail Key"
        # Raw key should NOT be in detail response
        assert "key" not in data

    @pytest.mark.asyncio
    async def test_get_api_key_not_found(
        self,
        client: AsyncClient,
        member_token: str,
        test_project: Project,
    ):
        """Non-existent key returns 404."""
        response = await client.get(
            f"/api/v1/projects/{test_project.id}/api-keys/00000000-0000-0000-0000-000000000000",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_get_api_key_forbidden(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_project: Project,
    ):
        """Non-member cannot get API key."""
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
            f"/api/v1/projects/{test_project.id}/api-keys/00000000-0000-0000-0000-000000000000",
            headers={"Authorization": f"Bearer {outsider_token}"},
        )
        assert response.status_code == 403


class TestAPIKeyUpdate:
    """Test API key update (enable/disable) endpoint."""

    @pytest.mark.asyncio
    async def test_disable_api_key(
        self,
        client: AsyncClient,
        member_token: str,
        test_project: Project,
    ):
        """Owner can disable API key."""
        create_resp = await client.post(
            f"/api/v1/projects/{test_project.id}/api-keys",
            json={"name": "To Disable"},
            headers={"Authorization": f"Bearer {member_token}"},
        )
        key_id = create_resp.json()["id"]
        
        response = await client.patch(
            f"/api/v1/projects/{test_project.id}/api-keys/{key_id}",
            json={"is_active": False},
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["is_active"] is False

    @pytest.mark.asyncio
    async def test_enable_api_key(
        self,
        client: AsyncClient,
        member_token: str,
        test_project: Project,
    ):
        """Owner can enable API key."""
        create_resp = await client.post(
            f"/api/v1/projects/{test_project.id}/api-keys",
            json={"name": "To Enable"},
            headers={"Authorization": f"Bearer {member_token}"},
        )
        key_id = create_resp.json()["id"]
        
        # First disable
        await client.patch(
            f"/api/v1/projects/{test_project.id}/api-keys/{key_id}",
            json={"is_active": False},
            headers={"Authorization": f"Bearer {member_token}"},
        )
        
        # Then enable
        response = await client.patch(
            f"/api/v1/projects/{test_project.id}/api-keys/{key_id}",
            json={"is_active": True},
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["is_active"] is True

    @pytest.mark.asyncio
    async def test_update_api_key_forbidden(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_project: Project,
    ):
        """Non-member cannot update API key."""
        outsider = User(
            id=new_id(),
            email="outsider@example.com",
            password_hash=hash_password("testpass123"),
            is_active=True,
        )
        db_session.add(outsider)
        await db_session.commit()
        
        outsider_token = create_access_token(subject=str(outsider.id))
        
        response = await client.patch(
            f"/api/v1/projects/{test_project.id}/api-keys/00000000-0000-0000-0000-000000000000",
            json={"is_active": False},
            headers={"Authorization": f"Bearer {outsider_token}"},
        )
        assert response.status_code == 403


class TestAPIKeyDeletion:
    """Test API key deletion endpoint."""

    @pytest.mark.asyncio
    async def test_delete_api_key_success(
        self,
        client: AsyncClient,
        member_token: str,
        test_project: Project,
        db_session: AsyncSession,
    ):
        """Owner can delete API key."""
        create_resp = await client.post(
            f"/api/v1/projects/{test_project.id}/api-keys",
            json={"name": "To Delete"},
            headers={"Authorization": f"Bearer {member_token}"},
        )
        key_id = create_resp.json()["id"]
        
        response = await client.delete(
            f"/api/v1/projects/{test_project.id}/api-keys/{key_id}",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 204
        
        # Verify deleted
        result = await db_session.execute(select(ApiKey).where(ApiKey.id == key_id))
        assert result.scalar_one_or_none() is None

    @pytest.mark.asyncio
    async def test_delete_api_key_forbidden(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_project: Project,
    ):
        """Non-member cannot delete API key."""
        outsider = User(
            id=new_id(),
            email="outsider@example.com",
            password_hash=hash_password("testpass123"),
            is_active=True,
        )
        db_session.add(outsider)
        await db_session.commit()
        
        outsider_token = create_access_token(subject=str(outsider.id))
        
        response = await client.delete(
            f"/api/v1/projects/{test_project.id}/api-keys/00000000-0000-0000-0000-000000000000",
            headers={"Authorization": f"Bearer {outsider_token}"},
        )
        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_delete_api_key_not_found(
        self,
        client: AsyncClient,
        member_token: str,
        test_project: Project,
    ):
        """Delete non-existent key returns 404."""
        response = await client.delete(
            f"/api/v1/projects/{test_project.id}/api-keys/00000000-0000-0000-0000-000000000000",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 404