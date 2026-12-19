"""Service for managing model providers and models."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from regis.db.models import Model, ModelProvider, ModelProvider, ModelStatus, ProviderKind, ProviderStatus, Project, ProjectMember, User


class ModelProviderService:
    """Service for managing model providers."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_provider(
        self,
        project_id: str,
        provider_id: str,
        name: str,
        kind: ProviderKind,
        base_url: str | None = None,
        default_headers: dict[str, str] | None = None,
        health_check_path: str | None = None,
        health_check_interval_sec: int = 60,
        rate_limit_requests_per_min: int | None = None,
        rate_limit_tokens_per_min: int | None = None,
        fallback_provider_id: str | None = None,
        circuit_breaker_threshold: int = 5,
        circuit_breaker_timeout_sec: int = 60,
        provider_metadata: dict[str, Any] | None = None,
        enabled: bool = True,
    ) -> ModelProvider:
        """Create a new model provider."""
        provider = ModelProvider(
            project_id=project_id,
            provider_id=provider_id,
            name=name,
            kind=kind,
            base_url=base_url,
            default_headers=default_headers or {},
            health_check_path=health_check_path,
            health_check_interval_sec=health_check_interval_sec,
            rate_limit_requests_per_min=rate_limit_requests_per_min,
            rate_limit_tokens_per_min=rate_limit_tokens_per_min,
            fallback_provider_id=fallback_provider_id,
            circuit_breaker_threshold=circuit_breaker_threshold,
            circuit_breaker_timeout_sec=circuit_breaker_timeout_sec,
            provider_metadata=provider_metadata or {},
            enabled=enabled,
        )
        self.session.add(provider)
        await self.session.flush()
        return provider

    async def get_provider(self, project_id: str, provider_id: str) -> ModelProvider | None:
        """Get a provider by ID."""
        result = await self.session.execute(
            select(ModelProvider).where(
                ModelProvider.project_id == project_id,
                ModelProvider.provider_id == provider_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_providers(
        self,
        project_id: str,
        kind: ProviderKind | None = None,
        enabled: bool | None = None,
        status: ProviderStatus | None = None,
    ) -> list[ModelProvider]:
        """List providers for a project with optional filters."""
        query = select(ModelProvider).where(ModelProvider.project_id == project_id)
        if kind:
            query = query.where(ModelProvider.kind == kind)
        if enabled is not None:
            query = query.where(ModelProvider.enabled == enabled)
        if status:
            query = query.where(ModelProvider.status == status)
        query = query.order_by(ModelProvider.provider_id)
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def update_provider(
        self,
        project_id: str,
        provider_id: str,
        **updates: Any,
    ) -> ModelProvider | None:
        """Update a provider."""
        provider = await self.get_provider(project_id, provider_id)
        if not provider:
            return None

        # Filter out None values and protected fields
        protected = {"id", "project_id", "provider_id", "created_at", "updated_at"}
        for key, value in updates.items():
            if key not in protected and value is not None:
                setattr(provider, key, value)

        await self.session.flush()
        return provider

    async def delete_provider(self, project_id: str, provider_id: str) -> bool:
        """Delete a provider."""
        provider = await self.get_provider(project_id, provider_id)
        if not provider:
            return False
        await self.session.delete(provider)
        await self.session.flush()
        return True

    async def update_provider_status(
        self,
        project_id: str,
        provider_id: str,
        status: ProviderStatus,
        health_check_result: dict[str, Any] | None = None,
    ) -> ModelProvider | None:
        """Update provider health status."""
        provider = await self.get_provider(project_id, provider_id)
        if not provider:
            return None
        provider.status = status
        if health_check_result is not None:
            provider.last_health_check_result = health_check_result
        provider.last_health_check_at = func.now()
        await self.session.flush()
        return provider


class ModelService:
    """Service for managing models."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_model(
        self,
        project_id: str,
        provider_id: str,  # This is the ModelProvider.id (UUID)
        model_id: str,
        name: str,
        capabilities: list[str] | None = None,
        context_window: int = 4096,
        max_output_tokens: int | None = None,
        input_price_per_1m_usd: float = 0,
        output_price_per_1m_usd: float = 0,
        embedding_dimensions: int | None = None,
        default_parameters: dict[str, Any] | None = None,
        supported_parameters: dict[str, Any] | None = None,
        model_metadata: dict[str, Any] | None = None,
    ) -> Model:
        """Create a new model."""
        model = Model(
            project_id=project_id,
            provider_id=provider_id,
            model_id=model_id,
            name=name,
            capabilities=capabilities or [],
            context_window=context_window,
            max_output_tokens=max_output_tokens,
            input_price_per_1m_usd=input_price_per_1m_usd,
            output_price_per_1m_usd=output_price_per_1m_usd,
            embedding_dimensions=embedding_dimensions,
            default_parameters=default_parameters or {},
            supported_parameters=supported_parameters,
            model_metadata=model_metadata or {},
        )
        self.session.add(model)
        await self.session.flush()
        return model

    async def get_model(self, project_id: str, model_id: str) -> Model | None:
        """Get a model by ID."""
        result = await self.session.execute(
            select(Model).where(
                Model.project_id == project_id,
                Model.model_id == model_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_model_by_provider_and_model_id(
        self, project_id: str, provider_id: str, model_id: str
    ) -> Model | None:
        """Get a model by provider ID and model ID."""
        result = await self.session.execute(
            select(Model).where(
                Model.project_id == project_id,
                Model.provider_id == provider_id,
                Model.model_id == model_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_models(
        self,
        project_id: str,
        provider_id: str | None = None,
        status: ModelStatus | None = None,
        capability: str | None = None,
    ) -> list[Model]:
        """List models for a project with optional filters."""
        query = select(Model).where(Model.project_id == project_id)
        if provider_id:
            query = query.where(Model.provider_id == provider_id)
        if status:
            query = query.where(Model.status == status)
        if capability:
            # Filter models that have this capability
            query = query.where(Model.capabilities.contains([capability]))
        query = query.order_by(Model.model_id)
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def update_model(
        self,
        project_id: str,
        model_id: str,
        **updates: Any,
    ) -> Model | None:
        """Update a model."""
        model = await self.get_model(project_id, model_id)
        if not model:
            return None

        protected = {"id", "project_id", "provider_id", "model_id", "created_at", "updated_at"}
        for key, value in updates.items():
            if key not in protected and value is not None:
                setattr(model, key, value)

        await self.session.flush()
        return model

    async def delete_model(self, project_id: str, model_id: str) -> bool:
        """Delete a model."""
        model = await self.get_model(project_id, model_id)
        if not model:
            return False
        await self.session.delete(model)
        await self.session.flush()
        return True

    async def set_model_status(
        self,
        project_id: str,
        model_id: str,
        status: ModelStatus,
        deprecated_reason: str | None = None,
    ) -> Model | None:
        """Set model status (active, deprecated, retired)."""
        model = await self.get_model(project_id, model_id)
        if not model:
            return None
        model.status = status
        if status == ModelStatus.DEPRECATED:
            from datetime import datetime, timezone
            model.deprecated_at = datetime.now(timezone.utc)
            if deprecated_reason:
                model.deprecated_reason = deprecated_reason
        await self.session.flush()
        return model