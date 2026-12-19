"""Attempt Token API endpoints (P2-7)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from regis.api.deps import get_db, get_project_id_from_api_key
from regis.services.attempt_tokens import AttemptTokenPayload, AttemptTokenService, GatewayAuth

router = APIRouter(prefix="", tags=["Attempt Tokens"])


# ============================================================================
# Request/Response Models
# ============================================================================


class IssueTokenRequest(BaseModel):
    """Request to issue an attempt token."""

    attempt_id: str = Field(..., description="Attempt ID")
    task_run_id: str = Field(..., description="Task run ID")
    scope: str = Field(default="both", pattern="^(gateway|mcp|both)$", description="Token scope")
    ttl_seconds: int = Field(default=3600, ge=60, le=86400, description="Token TTL in seconds")


class IssueTokenResponse(BaseModel):
    """Response with issued token."""

    token: str
    attempt_id: str
    task_run_id: str
    project_id: str
    scope: str
    expires_at: int


class ValidateTokenRequest(BaseModel):
    """Request to validate a token."""

    token: str = Field(..., description="Token to validate")


class ValidateTokenResponse(BaseModel):
    """Response with validated payload."""

    valid: bool
    payload: AttemptTokenPayload | None = None


class RevokeTokenRequest(BaseModel):
    """Request to revoke a token."""

    token: str = Field(..., description="Token to revoke")


class RevokeTokenResponse(BaseModel):
    """Response for revoke operation."""

    revoked: bool


# ============================================================================
# Dependencies
# ============================================================================


async def get_attempt_token_service_dep(session: AsyncSession = Depends(get_db)) -> AttemptTokenService:
    """FastAPI dependency for AttemptTokenService."""
    return AttemptTokenService(session)


async def get_gateway_auth_dep(
    token_service: AttemptTokenService = Depends(get_attempt_token_service_dep),
) -> GatewayAuth:
    """FastAPI dependency for GatewayAuth."""
    return GatewayAuth(token_service)


# ============================================================================
# Endpoints
# ============================================================================


@router.post(
    "/issue",
    response_model=IssueTokenResponse,
    summary="Issue an attempt-scoped token",
    description="Issues a short-lived JWT token for a specific task attempt. Token can be used for Gateway and/or MCP access.",
    status_code=status.HTTP_201_CREATED,
)
async def issue_attempt_token(
    request: IssueTokenRequest,
    project_id: str = Depends(get_project_id_from_api_key),
    session: AsyncSession = Depends(get_db),
    token_service: AttemptTokenService = Depends(get_attempt_token_service_dep),
) -> IssueTokenResponse:
    """Issue a new attempt token."""
    token = await token_service.issue_token(
        attempt_id=request.attempt_id,
        task_run_id=request.task_run_id,
        project_id=project_id,
        scope=request.scope,
        ttl_seconds=request.ttl_seconds,
    )

    # Decode to get expiry
    from jose import jwt
    from regis.core.config import get_settings

    settings = get_settings()
    payload = jwt.decode(token, settings.security.secret_key, algorithms=["HS256"])

    return IssueTokenResponse(
        token=token,
        attempt_id=request.attempt_id,
        task_run_id=request.task_run_id,
        project_id=project_id,
        scope=request.scope,
        expires_at=payload["exp"],
    )


@router.post(
    "/validate",
    response_model=ValidateTokenResponse,
    summary="Validate an attempt token",
    description="Validates an attempt token and returns its payload if valid.",
)
async def validate_attempt_token(
    request: ValidateTokenRequest,
    token_service: AttemptTokenService = Depends(get_attempt_token_service_dep),
) -> ValidateTokenResponse:
    """Validate an attempt token."""
    payload = await token_service.validate_token(request.token)
    return ValidateTokenResponse(valid=payload is not None, payload=payload)


@router.post(
    "/revoke",
    response_model=RevokeTokenResponse,
    summary="Revoke an attempt token",
    description="Revokes an attempt token (adds to denylist). Note: requires Redis for production use.",
)
async def revoke_attempt_token(
    request: RevokeTokenRequest,
    token_service: AttemptTokenService = Depends(get_attempt_token_service_dep),
) -> RevokeTokenResponse:
    """Revoke an attempt token."""
    revoked = await token_service.revoke_token(request.token)
    return RevokeTokenResponse(revoked=revoked)


# Dependency for protected endpoints
async def require_attempt_token(
    authorization: str | None = Header(None, alias="Authorization"),
    x_attempt_token: str | None = Header(None, alias="X-Attempt-Token"),
    gateway_auth: GatewayAuth = Depends(get_gateway_auth_dep),
    required_scope: str = "gateway",
) -> AttemptTokenPayload:
    """Require a valid attempt token for the request."""
    payload = await gateway_auth.authenticate_request(
        authorization=authorization,
        x_attempt_token=x_attempt_token,
        required_scope=required_scope,
    )
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing attempt token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return payload


# Convenience dependencies for different scopes
async def require_gateway_token(
    payload: AttemptTokenPayload = Depends(lambda: require_attempt_token(required_scope="gateway")),
) -> AttemptTokenPayload:
    return payload


async def require_mcp_token(
    payload: AttemptTokenPayload = Depends(lambda: require_attempt_token(required_scope="mcp")),
) -> AttemptTokenPayload:
    return payload


async def require_any_token(
    payload: AttemptTokenPayload = Depends(lambda: require_attempt_token(required_scope="both")),
) -> AttemptTokenPayload:
    return payload