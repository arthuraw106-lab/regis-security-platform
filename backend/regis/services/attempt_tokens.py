"""Per-attempt token authentication for Gateway/MCP (P2-7)."""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from regis.core.config import get_settings
from regis.core.ids import new_id
from regis.core.logging_setup import get_logger
from regis.db.models import Attempt, TaskRun

logger = get_logger(__name__)


@dataclass
class AttemptTokenPayload:
    """Payload for attempt-scoped JWT tokens."""
    sub: str  # attempt_id
    task_run_id: str
    project_id: str
    scope: str  # "gateway" | "mcp" | "both"
    iat: int
    exp: int
    jti: str


class AttemptTokenService:
    """Service for issuing and validating per-attempt tokens."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self._settings = get_settings()

    def _get_secret(self) -> str:
        """Get JWT secret from settings."""
        return self._settings.security.secret_key

    def _get_algorithm(self) -> str:
        """Get JWT algorithm."""
        return "HS256"

    async def issue_token(
        self,
        attempt_id: str,
        task_run_id: str,
        project_id: str,
        scope: str = "both",
        ttl_seconds: int = 3600,
    ) -> str:
        """Issue a short-lived token for a specific attempt."""
        # Verify attempt exists and belongs to task_run
        result = await self.session.execute(
            select(Attempt).where(
                Attempt.id == attempt_id,
                Attempt.task_run_id == task_run_id,
            )
        )
        attempt = result.scalar_one_or_none()
        if not attempt:
            raise ValueError(f"Attempt {attempt_id} not found for task_run {task_run_id}")

        now = int(time.time())
        payload = AttemptTokenPayload(
            sub=attempt_id,
            task_run_id=task_run_id,
            project_id=project_id,
            scope=scope,
            iat=now,
            exp=now + ttl_seconds,
            jti=new_id(),
        )

        token = jwt.encode(
            payload.__dict__,
            self._get_secret(),
            algorithm=self._get_algorithm(),
        )

        logger.info(
            "Attempt token issued",
            attempt_id=attempt_id,
            task_run_id=task_run_id,
            scope=scope,
            ttl_seconds=ttl_seconds,
        )

        return token

    async def validate_token(self, token: str) -> AttemptTokenPayload | None:
        """Validate and decode an attempt token."""
        try:
            payload = jwt.decode(
                token,
                self._get_secret(),
                algorithms=[self._get_algorithm()],
            )
            return AttemptTokenPayload(**payload)
        except JWTError as e:
            logger.warning("Invalid attempt token", error=str(e))
            return None

    async def get_attempt_from_token(self, token: str) -> Attempt | None:
        """Get the Attempt record from a valid token."""
        payload = await self.validate_token(token)
        if not payload:
            return None

        result = await self.session.execute(
            select(Attempt).where(Attempt.id == payload.sub)
        )
        return result.scalar_one_or_none()

    async def get_task_run_from_token(self, token: str) -> TaskRun | None:
        """Get the TaskRun record from a valid token."""
        payload = await self.validate_token(token)
        if not payload:
            return None

        result = await self.session.execute(
            select(TaskRun).where(TaskRun.id == payload.task_run_id)
        )
        return result.scalar_one_or_none()

    async def revoke_token(self, token: str) -> bool:
        """Revoke a token by adding its JTI to a denylist (placeholder - would need Redis)."""
        # In production, store revoked JTIs in Redis with TTL matching token expiry
        payload = await self.validate_token(token)
        if not payload:
            return False

        # TODO: Add to Redis denylist
        logger.info("Token revoked (placeholder)", jti=payload.jti)
        return True


class GatewayAuth:
    """Gateway authentication middleware for attempt tokens."""

    def __init__(self, token_service: AttemptTokenService):
        self.token_service = token_service

    async def authenticate_request(
        self,
        authorization: str | None,
        x_attempt_token: str | None,
        required_scope: str = "gateway",
    ) -> AttemptTokenPayload | None:
        """Authenticate a gateway request using attempt token."""
        token = None

        # Check Authorization header (Bearer)
        if authorization and authorization.startswith("Bearer "):
            token = authorization[7:]
        # Check X-Attempt-Token header
        elif x_attempt_token:
            token = x_attempt_token

        if not token:
            return None

        payload = await self.token_service.validate_token(token)
        if not payload:
            return None

        # Check scope
        if payload.scope not in (required_scope, "both"):
            logger.warning(
                "Token scope mismatch",
                required=required_scope,
                token_scope=payload.scope,
            )
            return None

        return payload


# Dependency for FastAPI
async def get_attempt_token_service(session: AsyncSession) -> AttemptTokenService:
    """FastAPI dependency for AttemptTokenService."""
    return AttemptTokenService(session)


async def get_gateway_auth(token_service: AttemptTokenService) -> GatewayAuth:
    """FastAPI dependency for GatewayAuth."""
    return GatewayAuth(token_service)