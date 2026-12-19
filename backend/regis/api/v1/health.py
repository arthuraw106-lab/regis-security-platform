"""Health check endpoints."""

from __future__ import annotations

from typing import TYPE_CHECKING

from fastapi import APIRouter, Depends
from sqlalchemy import text

from regis.api.deps import get_db
from regis.api.schemas import HealthResponse
from regis.core.config import get_settings
from regis.db.session import get_redis

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health_check(db: AsyncSession = Depends(get_db)) -> HealthResponse:
    """Health check endpoint."""
    settings = get_settings()

    # Check database
    db_status: str = "connected"
    try:
        await db.execute(text("SELECT 1"))
    except Exception:
        db_status = "disconnected"

    # Check Redis
    redis_status: str = "connected"
    try:
        redis = await get_redis()
        await redis.ping()
    except Exception:
        redis_status = "disconnected"

    overall_status: str = "healthy"
    if db_status == "disconnected" or redis_status == "disconnected":
        overall_status = "degraded" if db_status == "connected" else "unhealthy"

    return HealthResponse(
        status=overall_status,
        version=settings.version,
        database=db_status,
        redis=redis_status,
    )


@router.get("/health/ready")
async def readiness_check(db: AsyncSession = Depends(get_db)) -> dict[str, str]:
    """Readiness check for Kubernetes."""
    try:
        await db.execute(text("SELECT 1"))
        redis = await get_redis()
        await redis.ping()
        return {"status": "ready"}
    except Exception:
        return {"status": "not ready"}


@router.get("/health/live")
async def liveness_check() -> dict[str, str]:
    """Liveness check for Kubernetes."""
    return {"status": "alive"}