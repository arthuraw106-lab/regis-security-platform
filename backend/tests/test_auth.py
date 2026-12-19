"""Tests for authentication (Phase 1)."""

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from regis.api.schemas import TokenResponse
from regis.db.models import User
from regis.core.security import hash_password, verify_password, create_access_token
from regis.core.config import get_settings


class TestPasswordHashing:
    """Test password hashing and verification."""

    def test_hash_password_creates_hash(self):
        """Hash password produces a non-empty hash."""
        password = "testpass123"
        hashed = hash_password(password)
        assert hashed
        assert hashed != password
        assert len(hashed) > 20

    def test_verify_password_correct(self):
        """Verify correct password returns True."""
        password = "testpass123"
        hashed = hash_password(password)
        assert verify_password(password, hashed) is True

    def test_verify_password_incorrect(self):
        """Verify incorrect password returns False."""
        password = "testpass123"
        hashed = hash_password(password)
        assert verify_password("wrongpass", hashed) is False

    def test_different_hashes_for_same_password(self):
        """Two hashes of same password should differ (bcrypt salt)."""
        password = "testpass123"
        hash1 = hash_password(password)
        hash2 = hash_password(password)
        assert hash1 != hash2
        assert verify_password(password, hash1)
        assert verify_password(password, hash2)


class TestTokenCreation:
    """Test JWT token creation."""

    def test_create_access_token(self):
        """Create access token with subject."""
        subject = "test-user-id"
        token = create_access_token(subject=subject)
        assert token
        assert isinstance(token, str)
        assert len(token.split(".")) == 3  # JWT has 3 parts

    def test_token_contains_subject(self):
        """Token payload contains subject."""
        from jose import jwt
        settings = get_settings()
        subject = "test-user-id"
        token = create_access_token(subject=subject)
        payload = jwt.decode(token, settings.security.secret_key, algorithms=[settings.security.jwt_algorithm])
        assert payload["sub"] == subject


class TestLoginEndpoint:
    """Test /auth/login endpoint."""

    @pytest.mark.asyncio
    async def test_login_success(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_user: User,
    ):
        """Valid credentials return access and refresh tokens."""
        response = await client.post(
            "/api/v1/auth/login",
            json={"email": "test@example.com", "password": "testpass123"},
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"
        assert "expires_in" in data

    @pytest.mark.asyncio
    async def test_login_wrong_password(
        self,
        client: AsyncClient,
        test_user: User,
    ):
        """Wrong password returns 401."""
        response = await client.post(
            "/api/v1/auth/login",
            json={"email": "test@example.com", "password": "wrongpass"},
        )
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_login_nonexistent_user(
        self,
        client: AsyncClient,
    ):
        """Nonexistent user returns 401 (not 404 for security)."""
        response = await client.post(
            "/api/v1/auth/login",
            json={"email": "nonexistent@example.com", "password": "testpass123"},
        )
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_login_inactive_user(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
    ):
        """Inactive user cannot login."""
        from regis.core.ids import new_id
        from regis.core.security import hash_password
        
        inactive_user = User(
            id=new_id(),
            email="inactive@example.com",
            password_hash=hash_password("testpass123"),
            is_active=False,
        )
        db_session.add(inactive_user)
        await db_session.commit()

        response = await client.post(
            "/api/v1/auth/login",
            json={"email": "inactive@example.com", "password": "testpass123"},
        )
        assert response.status_code == 403  # Inactive users get 403 Forbidden


class TestRefreshEndpoint:
    """Test /auth/refresh endpoint."""

    @pytest.mark.asyncio
    async def test_refresh_success(
        self,
        client: AsyncClient,
        test_user: User,
    ):
        """Valid refresh token returns new access token."""
        # First login to get refresh token
        login_resp = await client.post(
            "/api/v1/auth/login",
            json={"email": "test@example.com", "password": "testpass123"},
        )
        refresh_token = login_resp.json()["refresh_token"]

        # Use refresh token
        response = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": refresh_token},
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"

    @pytest.mark.asyncio
    async def test_refresh_invalid_token(
        self,
        client: AsyncClient,
    ):
        """Invalid refresh token returns 401."""
        response = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": "invalid.token.here"},
        )
        assert response.status_code == 401


class TestMeEndpoint:
    """Test /auth/me endpoint."""

    @pytest.mark.asyncio
    async def test_me_with_valid_token(
        self,
        client: AsyncClient,
        test_user: User,
    ):
        """Valid token returns user info."""
        login_resp = await client.post(
            "/api/v1/auth/login",
            json={"email": "test@example.com", "password": "testpass123"},
        )
        access_token = login_resp.json()["access_token"]

        response = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["email"] == "test@example.com"
        assert data["id"] == str(test_user.id)
        assert "is_active" in data
        assert "is_superuser" in data

    @pytest.mark.asyncio
    async def test_me_without_token(
        self,
        client: AsyncClient,
    ):
        """Missing token returns 401."""
        response = await client.get("/api/v1/auth/me")
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_me_with_invalid_token(
        self,
        client: AsyncClient,
    ):
        """Invalid token returns 401."""
        response = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": "Bearer invalid.token.here"},
        )
        assert response.status_code == 401