"""Model providers and models API endpoints."""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from regis.api.deps import get_current_user, get_db
from regis.db.models import (
    Model,
    ModelProvider,
    ModelStatus,
    ModelCapability,
    Project,
    ProjectMember,
    ProviderKind,
    ProviderStatus,
    User,
)
from regis.services.model_providers import ModelProviderService, ModelService

router = APIRouter(prefix="/projects/{project_id}/providers", tags=["model-providers"])


# ============================================================================
# Schemas
# ============================================================================

class ModelProviderCreate(BaseModel):
    """Request to create a model provider."""

    provider_id: str = Field(..., description="Unique provider identifier (e.g., 'openai', 'anthropic', 'azure-eastus')")
    name: str = Field(..., description="Human-readable name")
    kind: ProviderKind = Field(..., description="Provider kind")
    base_url: str | None = Field(None, description="Base URL for API (for OpenAI-compatible, Azure, etc.)")
    default_headers: dict[str, str] = Field(default_factory=dict, description="Default headers to include in requests")
    health_check_path: str | None = Field(None, description="Health check endpoint path")
    health_check_interval_sec: int = Field(60, description="Health check interval in seconds")
    rate_limit_requests_per_min: int | None = Field(None, description="Provider-level rate limit (requests/min)")
    rate_limit_tokens_per_min: int | None = Field(None, description="Provider-level rate limit (tokens/min)")
    fallback_provider_id: str | None = Field(None, description="Fallback provider identifier")
    circuit_breaker_threshold: int = Field(5, description="Circuit breaker failure threshold")
    circuit_breaker_timeout_sec: int = Field(60, description="Circuit breaker timeout in seconds")
    provider_metadata: dict[str, Any] = Field(default_factory=dict, description="Additional provider metadata")
    enabled: bool = Field(True, description="Whether the provider is enabled")


class ModelProviderUpdate(BaseModel):
    """Request to update a model provider."""

    name: str | None = None
    base_url: str | None = None
    default_headers: dict[str, str] | None = None
    health_check_path: str | None = None
    health_check_interval_sec: int | None = None
    rate_limit_requests_per_min: int | None = None
    rate_limit_tokens_per_min: int | None = None
    fallback_provider_id: str | None = None
    circuit_breaker_threshold: int | None = None
    circuit_breaker_timeout_sec: int | None = None
    provider_metadata: dict[str, Any] | None = None
    enabled: bool | None = None


class ModelProviderRead(BaseModel):
    """Model provider response."""

    id: UUID
    project_id: UUID
    provider_id: str
    name: str
    kind: ProviderKind
    base_url: str | None
    default_headers: dict[str, str]
    health_check_path: str | None
    health_check_interval_sec: int
    rate_limit_requests_per_min: int | None
    rate_limit_tokens_per_min: int | None
    fallback_provider_id: str | None
    circuit_breaker_threshold: int
    circuit_breaker_timeout_sec: int
    status: ProviderStatus
    last_health_check_at: str | None
    last_health_check_result: dict[str, Any] | None
    provider_metadata: dict[str, Any]
    enabled: bool
    created_at: str
    updated_at: str

    class Config:
        from_attributes = True


class ModelCreate(BaseModel):
    """Request to create a model."""

    model_id: str = Field(..., description="Model identifier (e.g., 'gpt-4o', 'claude-3-5-sonnet')")
    name: str = Field(..., description="Human-readable name")
    capabilities: list[ModelCapability] = Field(default_factory=list, description="Model capabilities")
    context_window: int = Field(4096, description="Context window size")
    max_output_tokens: int | None = Field(None, description="Maximum output tokens")
    input_price_per_1m_usd: float = Field(0, description="Input price per 1M tokens (USD)")
    output_price_per_1m_usd: float = Field(0, description="Output price per 1M tokens (USD)")
    embedding_dimensions: int | None = Field(None, description="Embedding dimensions (for embedding models)")
    default_parameters: dict[str, Any] = Field(default_factory=dict, description="Default model parameters")
    supported_parameters: dict[str, Any] | None = Field(None, description="Supported parameters schema")
    model_metadata: dict[str, Any] = Field(default_factory=dict, description="Additional model metadata")


class ModelUpdate(BaseModel):
    """Request to update a model."""

    name: str | None = None
    capabilities: list[ModelCapability] | None = None
    context_window: int | None = None
    max_output_tokens: int | None = None
    input_price_per_1m_usd: float | None = None
    output_price_per_1m_usd: float | None = None
    embedding_dimensions: int | None = None
    default_parameters: dict[str, Any] | None = None
    supported_parameters: dict[str, Any] | None = None
    model_metadata: dict[str, Any] | None = None


class ModelRead(BaseModel):
    """Model response."""

    id: UUID
    project_id: UUID
    provider_id: UUID
    model_id: str
    name: str
    capabilities: list[ModelCapability]
    context_window: int
    max_output_tokens: int | None
    input_price_per_1m_usd: float
    output_price_per_1m_usd: float
    embedding_dimensions: int | None
    default_parameters: dict[str, Any]
    supported_parameters: dict[str, Any] | None
    status: ModelStatus
    deprecated_at: str | None
    deprecated_reason: str | None
    model_metadata: dict[str, Any]
    created_at: str
    updated_at: str

    class Config:
        from_attributes = True


class ModelProviderStatusUpdate(BaseModel):
    """Request to update provider health status."""

    status: ProviderStatus
    health_check_result: dict[str, Any] | None = None


class ModelStatusUpdate(BaseModel):
    """Request to update model status."""

    status: ModelStatus
    deprecated_reason: str | None = None


# ============================================================================
# Helpers
# ============================================================================

async def _verify_project_owner(
    project_id: UUID,
    current_user: User,
    db: AsyncSession,
) -> ProjectMember:
    """Verify user is a project owner."""
    project = await db.get(Project, str(project_id))
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    result = await db.execute(
        select(ProjectMember).where(
            ProjectMember.project_id == str(project_id),
            ProjectMember.user_id == current_user.id,
        )
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=403, detail="Not a member of this project")

    if member.role != "owner":
        raise HTTPException(status_code=403, detail="Only project owners can manage model providers and models")

    return member


# ============================================================================
# Model Provider Endpoints
# ============================================================================

@router.post(
    "",
    response_model=ModelProviderRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create model provider",
)
async def create_model_provider(
    project_id: UUID,
    data: ModelProviderCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new model provider for the project."""
    await _verify_project_owner(project_id, current_user, db)

    service = ModelProviderService(db)
    try:
        provider = await service.create_provider(
            project_id=str(project_id),
            provider_id=data.provider_id,
            name=data.name,
            kind=data.kind,
            base_url=data.base_url,
            default_headers=data.default_headers,
            health_check_path=data.health_check_path,
            health_check_interval_sec=data.health_check_interval_sec,
            rate_limit_requests_per_min=data.rate_limit_requests_per_min,
            rate_limit_tokens_per_min=data.rate_limit_tokens_per_min,
            fallback_provider_id=data.fallback_provider_id,
            circuit_breaker_threshold=data.circuit_breaker_threshold,
            circuit_breaker_timeout_sec=data.circuit_breaker_timeout_sec,
            provider_metadata=data.provider_metadata,
            enabled=data.enabled,
        )
        await db.commit()
        return ModelProviderRead(
            id=provider.id,
            project_id=provider.project_id,
            provider_id=provider.provider_id,
            name=provider.name,
            kind=provider.kind,
            base_url=provider.base_url,
            default_headers=provider.default_headers,
            health_check_path=provider.health_check_path,
            health_check_interval_sec=provider.health_check_interval_sec,
            rate_limit_requests_per_min=provider.rate_limit_requests_per_min,
            rate_limit_tokens_per_min=provider.rate_limit_tokens_per_min,
            fallback_provider_id=provider.fallback_provider_id,
            circuit_breaker_threshold=provider.circuit_breaker_threshold,
            circuit_breaker_timeout_sec=provider.circuit_breaker_timeout_sec,
            status=provider.status,
            last_health_check_at=provider.last_health_check_at.isoformat() if provider.last_health_check_at else None,
            last_health_check_result=provider.last_health_check_result,
            provider_metadata=provider.provider_metadata,
            enabled=provider.enabled,
            created_at=provider.created_at.isoformat(),
            updated_at=provider.updated_at.isoformat(),
        )
    except Exception as e:
        if "uq_model_provider" in str(e):
            raise HTTPException(
                status_code=409,
                detail=f"Provider '{data.provider_id}' already exists in this project",
            )
        raise


@router.get(
    "",
    response_model=list[ModelProviderRead],
    summary="List model providers",
)
async def list_model_providers(
    project_id: UUID,
    kind: ProviderKind | None = Query(None, description="Filter by provider kind"),
    enabled: bool | None = Query(None, description="Filter by enabled status"),
    status: ProviderStatus | None = Query(None, description="Filter by health status"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List all model providers for the project."""
    project = await db.get(Project, str(project_id))
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    result = await db.execute(
        select(ProjectMember).where(
            ProjectMember.project_id == str(project_id),
            ProjectMember.user_id == current_user.id,
        )
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=403, detail="Not a member of this project")

    service = ModelProviderService(db)
    providers = await service.list_providers(
        project_id=str(project_id),
        kind=kind,
        enabled=enabled,
        status=status,
    )
    return [
        ModelProviderRead(
            id=p.id,
            project_id=p.project_id,
            provider_id=p.provider_id,
            name=p.name,
            kind=p.kind,
            base_url=p.base_url,
            default_headers=p.default_headers,
            health_check_path=p.health_check_path,
            health_check_interval_sec=p.health_check_interval_sec,
            rate_limit_requests_per_min=p.rate_limit_requests_per_min,
            rate_limit_tokens_per_min=p.rate_limit_tokens_per_min,
            fallback_provider_id=p.fallback_provider_id,
            circuit_breaker_threshold=p.circuit_breaker_threshold,
            circuit_breaker_timeout_sec=p.circuit_breaker_timeout_sec,
            status=p.status,
            last_health_check_at=p.last_health_check_at.isoformat() if p.last_health_check_at else None,
            last_health_check_result=p.last_health_check_result,
            provider_metadata=p.provider_metadata,
            enabled=p.enabled,
            created_at=p.created_at.isoformat(),
            updated_at=p.updated_at.isoformat(),
        )
        for p in providers
    ]


@router.get(
    "/{provider_id}",
    response_model=ModelProviderRead,
    summary="Get model provider",
)
async def get_model_provider(
    project_id: UUID,
    provider_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get a model provider by ID."""
    project = await db.get(Project, str(project_id))
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    result = await db.execute(
        select(ProjectMember).where(
            ProjectMember.project_id == str(project_id),
            ProjectMember.user_id == current_user.id,
        )
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=403, detail="Not a member of this project")

    service = ModelProviderService(db)
    provider = await service.get_provider(str(project_id), provider_id)
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")

    return ModelProviderRead(
        id=provider.id,
        project_id=provider.project_id,
        provider_id=provider.provider_id,
        name=provider.name,
        kind=provider.kind,
        base_url=provider.base_url,
        default_headers=provider.default_headers,
        health_check_path=provider.health_check_path,
        health_check_interval_sec=provider.health_check_interval_sec,
        rate_limit_requests_per_min=provider.rate_limit_requests_per_min,
        rate_limit_tokens_per_min=provider.rate_limit_tokens_per_min,
        fallback_provider_id=provider.fallback_provider_id,
        circuit_breaker_threshold=provider.circuit_breaker_threshold,
        circuit_breaker_timeout_sec=provider.circuit_breaker_timeout_sec,
        status=provider.status,
        last_health_check_at=provider.last_health_check_at.isoformat() if provider.last_health_check_at else None,
        last_health_check_result=provider.last_health_check_result,
        provider_metadata=provider.provider_metadata,
        enabled=provider.enabled,
        created_at=provider.created_at.isoformat(),
        updated_at=provider.updated_at.isoformat(),
    )


@router.patch(
    "/{provider_id}",
    response_model=ModelProviderRead,
    summary="Update model provider",
)
async def update_model_provider(
    project_id: UUID,
    provider_id: str,
    data: ModelProviderUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update a model provider."""
    await _verify_project_owner(project_id, current_user, db)

    service = ModelProviderService(db)
    provider = await service.update_provider(str(project_id), provider_id, **data.model_dump(exclude_unset=True))
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")

    await db.commit()
    return ModelProviderRead(
        id=provider.id,
        project_id=provider.project_id,
        provider_id=provider.provider_id,
        name=provider.name,
        kind=provider.kind,
        base_url=provider.base_url,
        default_headers=provider.default_headers,
        health_check_path=provider.health_check_path,
        health_check_interval_sec=provider.health_check_interval_sec,
        rate_limit_requests_per_min=provider.rate_limit_requests_per_min,
        rate_limit_tokens_per_min=provider.rate_limit_tokens_per_min,
        fallback_provider_id=provider.fallback_provider_id,
        circuit_breaker_threshold=provider.circuit_breaker_threshold,
        circuit_breaker_timeout_sec=provider.circuit_breaker_timeout_sec,
        status=provider.status,
        last_health_check_at=provider.last_health_check_at.isoformat() if provider.last_health_check_at else None,
        last_health_check_result=provider.last_health_check_result,
        provider_metadata=provider.provider_metadata,
        enabled=provider.enabled,
        created_at=provider.created_at.isoformat(),
        updated_at=provider.updated_at.isoformat(),
    )


@router.delete(
    "/{provider_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete model provider",
)
async def delete_model_provider(
    project_id: UUID,
    provider_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a model provider."""
    await _verify_project_owner(project_id, current_user, db)

    service = ModelProviderService(db)
    deleted = await service.delete_provider(str(project_id), provider_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Provider not found")

    await db.commit()


@router.patch(
    "/{provider_id}/status",
    response_model=ModelProviderRead,
    summary="Update provider health status",
)
async def update_provider_status(
    project_id: UUID,
    provider_id: str,
    data: ModelProviderStatusUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update provider health status (for health check jobs)."""
    await _verify_project_owner(project_id, current_user, db)

    service = ModelProviderService(db)
    provider = await service.update_provider_status(
        str(project_id),
        provider_id,
        data.status,
        data.health_check_result,
    )
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")

    await db.commit()
    return ModelProviderRead(
        id=provider.id,
        project_id=provider.project_id,
        provider_id=provider.provider_id,
        name=provider.name,
        kind=provider.kind,
        base_url=provider.base_url,
        default_headers=provider.default_headers,
        health_check_path=provider.health_check_path,
        health_check_interval_sec=provider.health_check_interval_sec,
        rate_limit_requests_per_min=provider.rate_limit_requests_per_min,
        rate_limit_tokens_per_min=provider.rate_limit_tokens_per_min,
        fallback_provider_id=provider.fallback_provider_id,
        circuit_breaker_threshold=provider.circuit_breaker_threshold,
        circuit_breaker_timeout_sec=provider.circuit_breaker_timeout_sec,
        status=provider.status,
        last_health_check_at=provider.last_health_check_at.isoformat() if provider.last_health_check_at else None,
        last_health_check_result=provider.last_health_check_result,
        provider_metadata=provider.provider_metadata,
        enabled=provider.enabled,
        created_at=provider.created_at.isoformat(),
        updated_at=provider.updated_at.isoformat(),
    )


# ============================================================================
# Model Endpoints
# ============================================================================

model_router = APIRouter(prefix="/{provider_id}/models", tags=["models"])


@model_router.post(
    "",
    response_model=ModelRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create model",
)
async def create_model(
    project_id: UUID,
    provider_id: str,
    data: ModelCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new model for a provider."""
    await _verify_project_owner(project_id, current_user, db)

    # Verify provider exists and belongs to project
    provider_result = await db.execute(
        select(ModelProvider).where(
            ModelProvider.project_id == str(project_id),
            ModelProvider.provider_id == provider_id,
        )
    )
    provider = provider_result.scalar_one_or_none()
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")

    service = ModelService(db)
    try:
        model = await service.create_model(
            project_id=str(project_id),
            provider_id=str(provider.id),  # Use the provider's UUID
            model_id=data.model_id,
            name=data.name,
            capabilities=[c.value for c in data.capabilities] if data.capabilities else [],
            context_window=data.context_window,
            max_output_tokens=data.max_output_tokens,
            input_price_per_1m_usd=data.input_price_per_1m_usd,
            output_price_per_1m_usd=data.output_price_per_1m_usd,
            embedding_dimensions=data.embedding_dimensions,
            default_parameters=data.default_parameters,
            supported_parameters=data.supported_parameters,
            model_metadata=data.model_metadata,
        )
        await db.commit()
        return ModelRead(
            id=model.id,
            project_id=model.project_id,
            provider_id=model.provider_id,
            model_id=model.model_id,
            name=model.name,
            capabilities=model.capabilities,
            context_window=model.context_window,
            max_output_tokens=model.max_output_tokens,
            input_price_per_1m_usd=float(model.input_price_per_1m_usd),
            output_price_per_1m_usd=float(model.output_price_per_1m_usd),
            embedding_dimensions=model.embedding_dimensions,
            default_parameters=model.default_parameters,
            supported_parameters=model.supported_parameters,
            status=model.status,
            deprecated_at=model.deprecated_at.isoformat() if model.deprecated_at else None,
            deprecated_reason=model.deprecated_reason,
            model_metadata=model.model_metadata,
            created_at=model.created_at.isoformat(),
            updated_at=model.updated_at.isoformat(),
        )
    except Exception as e:
        if "uq_model_provider_model" in str(e):
            raise HTTPException(
                status_code=409,
                detail=f"Model '{data.model_id}' already exists for provider '{provider_id}'",
            )
        raise


@model_router.get(
    "",
    response_model=list[ModelRead],
    summary="List models",
)
async def list_models(
    project_id: UUID,
    provider_id: str,
    status: ModelStatus | None = Query(None, description="Filter by model status"),
    capability: ModelCapability | None = Query(None, description="Filter by capability"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List all models for a provider."""
    project = await db.get(Project, str(project_id))
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    result = await db.execute(
        select(ProjectMember).where(
            ProjectMember.project_id == str(project_id),
            ProjectMember.user_id == current_user.id,
        )
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=403, detail="Not a member of this project")

    # Verify provider exists
    provider_result = await db.execute(
        select(ModelProvider).where(
            ModelProvider.project_id == str(project_id),
            ModelProvider.provider_id == provider_id,
        )
    )
    provider = provider_result.scalar_one_or_none()
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")

    service = ModelService(db)
    models = await service.list_models(
        project_id=str(project_id),
        provider_id=str(provider.id),
        status=status,
        capability=capability.value if capability else None,
    )
    return [
        ModelRead(
            id=m.id,
            project_id=m.project_id,
            provider_id=m.provider_id,
            model_id=m.model_id,
            name=m.name,
            capabilities=m.capabilities,
            context_window=m.context_window,
            max_output_tokens=m.max_output_tokens,
            input_price_per_1m_usd=float(m.input_price_per_1m_usd),
            output_price_per_1m_usd=float(m.output_price_per_1m_usd),
            embedding_dimensions=m.embedding_dimensions,
            default_parameters=m.default_parameters,
            supported_parameters=m.supported_parameters,
            status=m.status,
            deprecated_at=m.deprecated_at.isoformat() if m.deprecated_at else None,
            deprecated_reason=m.deprecated_reason,
            model_metadata=m.model_metadata,
            created_at=m.created_at.isoformat(),
            updated_at=m.updated_at.isoformat(),
        )
        for m in models
    ]


@model_router.get(
    "/{model_id}",
    response_model=ModelRead,
    summary="Get model",
)
async def get_model(
    project_id: UUID,
    provider_id: str,
    model_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get a model by ID."""
    project = await db.get(Project, str(project_id))
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    result = await db.execute(
        select(ProjectMember).where(
            ProjectMember.project_id == str(project_id),
            ProjectMember.user_id == current_user.id,
        )
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=403, detail="Not a member of this project")

    service = ModelService(db)
    model = await service.get_model_by_provider_and_model_id(str(project_id), provider_id, model_id)
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")

    return ModelRead(
        id=model.id,
        project_id=model.project_id,
        provider_id=model.provider_id,
        model_id=model.model_id,
        name=model.name,
        capabilities=model.capabilities,
        context_window=model.context_window,
        max_output_tokens=model.max_output_tokens,
        input_price_per_1m_usd=float(model.input_price_per_1m_usd),
        output_price_per_1m_usd=float(model.output_price_per_1m_usd),
        embedding_dimensions=model.embedding_dimensions,
        default_parameters=model.default_parameters,
        supported_parameters=model.supported_parameters,
        status=model.status,
        deprecated_at=model.deprecated_at.isoformat() if model.deprecated_at else None,
        deprecated_reason=model.deprecated_reason,
        model_metadata=model.model_metadata,
        created_at=model.created_at.isoformat(),
        updated_at=model.updated_at.isoformat(),
    )


@model_router.patch(
    "/{model_id}",
    response_model=ModelRead,
    summary="Update model",
)
async def update_model(
    project_id: UUID,
    provider_id: str,
    model_id: str,
    data: ModelUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update a model."""
    await _verify_project_owner(project_id, current_user, db)

    service = ModelService(db)
    model = await service.get_model_by_provider_and_model_id(str(project_id), provider_id, model_id)
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")

    # Convert capabilities if provided
    updates = data.model_dump(exclude_unset=True)
    if "capabilities" in updates and updates["capabilities"] is not None:
        updates["capabilities"] = [c.value for c in updates["capabilities"]]

    model = await service.update_model(str(project_id), str(model.id), **updates)
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")

    await db.commit()

    return ModelRead(
        id=model.id,
        project_id=model.project_id,
        provider_id=model.provider_id,
        model_id=model.model_id,
        name=model.name,
        capabilities=model.capabilities,
        context_window=model.context_window,
        max_output_tokens=model.max_output_tokens,
        input_price_per_1m_usd=float(model.input_price_per_1m_usd),
        output_price_per_1m_usd=float(model.output_price_per_1m_usd),
        embedding_dimensions=model.embedding_dimensions,
        default_parameters=model.default_parameters,
        supported_parameters=model.supported_parameters,
        status=model.status,
        deprecated_at=model.deprecated_at.isoformat() if model.deprecated_at else None,
        deprecated_reason=model.deprecated_reason,
        model_metadata=model.model_metadata,
        created_at=model.created_at.isoformat(),
        updated_at=model.updated_at.isoformat(),
    )


@model_router.delete(
    "/{model_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete model",
)
async def delete_model(
    project_id: UUID,
    provider_id: str,
    model_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a model."""
    await _verify_project_owner(project_id, current_user, db)

    service = ModelService(db)
    model = await service.get_model_by_provider_and_model_id(str(project_id), provider_id, model_id)
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")

    deleted = await service.delete_model(str(project_id), str(model.id))
    if not deleted:
        raise HTTPException(status_code=404, detail="Model not found")

    await db.commit()


@model_router.patch(
    "/{model_id}/status",
    response_model=ModelRead,
    summary="Update model status",
)
async def update_model_status(
    project_id: UUID,
    provider_id: str,
    model_id: str,
    data: ModelStatusUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update model status (active, deprecated, retired)."""
    await _verify_project_owner(project_id, current_user, db)

    service = ModelService(db)
    model = await service.get_model_by_provider_and_model_id(str(project_id), provider_id, model_id)
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")

    model = await service.set_model_status(
        str(project_id),
        str(model.id),
        data.status,
        data.deprecated_reason,
    )
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    await db.commit()

    return ModelRead(
        id=model.id,
        project_id=model.project_id,
        provider_id=model.provider_id,
        model_id=model.model_id,
        name=model.name,
        capabilities=model.capabilities,
        context_window=model.context_window,
        max_output_tokens=model.max_output_tokens,
        input_price_per_1m_usd=float(model.input_price_per_1m_usd),
        output_price_per_1m_usd=float(model.output_price_per_1m_usd),
        embedding_dimensions=model.embedding_dimensions,
        default_parameters=model.default_parameters,
        supported_parameters=model.supported_parameters,
        status=model.status,
        deprecated_at=model.deprecated_at.isoformat() if model.deprecated_at else None,
        deprecated_reason=model.deprecated_reason,
        model_metadata=model.model_metadata,
        created_at=model.created_at.isoformat(),
        updated_at=model.updated_at.isoformat(),
    )


# Include model router in provider router
router.include_router(model_router)