"""FastAPI dependencies."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Annotated

from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from regis.api.schemas import UserRead
from regis.core.config import get_settings
from regis.core.security import decode_token, hash_api_key
from regis.db.models import ApiKey, Project, ProjectMember, User
from regis.db.session import get_db_session as get_async_session

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator

security = HTTPBearer(auto_error=False)
settings = get_settings()


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency for database session."""
    async for session in get_async_session():
        yield session


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(security)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> UserRead:
    """Get current authenticated user from JWT token."""
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_token(credentials.credentials)
    if not payload or payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload",
            headers={"WWW-Authenticate": "Bearer"},
        )

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User is inactive",
        )

    return UserRead.model_validate(user)


async def get_current_user_optional(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(security)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> UserRead | None:
    """Get current user if authenticated, otherwise return None."""
    if not credentials:
        return None
    try:
        return await get_current_user(credentials, db)
    except HTTPException:
        return None


# Type aliases for dependency injection
CurrentUser = Annotated[UserRead, Depends(get_current_user)]
OptionalUser = Annotated[UserRead | None, Depends(get_current_user_optional)]


async def get_api_key(
    request: Request,
    authorization: Annotated[str | None, Header(alias="Authorization")] = None,
    x_api_key: Annotated[str | None, Header(alias="X-API-Key")] = None,
    db: Annotated[AsyncSession, Depends(get_db)] = None,
) -> ApiKey:
    """Authenticate via API key (Bearer token or X-API-Key header)."""
    api_key_str = None

    if authorization and authorization.startswith("Bearer "):
        api_key_str = authorization[7:]
    elif x_api_key:
        api_key_str = x_api_key

    if not api_key_str:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API key required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Extract prefix and hash the key for lookup
    if not api_key_str.startswith(settings.security.api_key_prefix):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key format",
        )

    key_hash = hash_api_key(api_key_str)

    result = await db.execute(
        select(ApiKey).where(ApiKey.key_hash == key_hash, ApiKey.is_active)
    )
    api_key = result.scalar_one_or_none()

    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or inactive API key",
        )

    if api_key.expires_at and api_key.expires_at < datetime.now():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API key expired",
        )

    # Update last_used_at
    api_key.last_used_at = datetime.now()
    await db.commit()

    # Set request state for audit logging
    request.state.project_id = str(api_key.project_id)
    request.state.user_id = str(api_key.user_id)
    request.state.api_key_id = str(api_key.id)

    return api_key


async def get_project_id_from_api_key(api_key: Annotated[ApiKey, Depends(get_api_key)]) -> str:
    """Extract project ID from authenticated API key."""
    return str(api_key.project_id)


async def verify_project_access(
    project_id: str,
    user: UserRead,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> str:
    """Verify user has access to project (owner or member). Returns project_id on success."""
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # Owner has access
    if str(project.owner_id) == str(user.id):
        return project_id

    # Check membership
    result = await db.execute(
        select(ProjectMember).where(
            ProjectMember.project_id == project_id,
            ProjectMember.user_id == str(user.id),
        )
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=403, detail="Access denied to project")

    return project_id


async def get_idempotency_key(
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
    db: Annotated[AsyncSession, Depends(get_db)] = None,
    project_id: str = Depends(get_project_id_from_api_key),
) -> str | None:
    """Handle idempotency key for safe retries. Returns cached response body or None."""
    if not idempotency_key:
        return None

    from regis.core.idempotency import check_idempotency, store_idempotency

    # Check if we have a cached response
    cached = await check_idempotency(db, project_id, idempotency_key)
    if cached:
        return cached

    # Store the key for this request
    await store_idempotency(db, project_id, idempotency_key, {})
    return None