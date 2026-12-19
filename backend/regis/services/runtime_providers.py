"""Bridge between database provider configs and runtime gateway/registry.

This service syncs database-configured providers (ModelProvider + ProviderCredential)
into the runtime ProviderRegistry used by the Gateway.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import select

from regis.core.credential_encryption import get_credential_envelope
from regis.db.models import (
    Model,
    ModelProvider,
    ModelStatus,
    ProviderCredential,
    ProviderKind,
    ProviderStatus,
)
from regis.providers import (
    ModelCapability,
    ModelInfo,
    ProviderConfig,
    ProviderType,
)
from regis.providers.registry import ProviderRegistry, get_registry
from regis.services.provider_credentials import ProviderCredentialService

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


KIND_TO_PROVIDER_TYPE = {
    ProviderKind.OPENAI_COMPATIBLE: ProviderType.OPENAI_COMPATIBLE,
    ProviderKind.ANTHROPIC: ProviderType.ANTHROPIC,
    ProviderKind.GEMINI: ProviderType.GEMINI,
    ProviderKind.AZURE_OPENAI: ProviderType.OPENAI_COMPATIBLE,
    ProviderKind.BEDROCK: ProviderType.OPENAI_COMPATIBLE,
    ProviderKind.VERTEX_AI: ProviderType.OPENAI_COMPATIBLE,
    ProviderKind.HUGGINGFACE: ProviderType.OPENAI_COMPATIBLE,
    ProviderKind.OLLAMA: ProviderType.OPENAI_COMPATIBLE,
    ProviderKind.LOCAL: ProviderType.OPENAI_COMPATIBLE,
    ProviderKind.CUSTOM: ProviderType.OPENAI_COMPATIBLE,
}


class RuntimeProviderService:
    """Sync database provider configurations to runtime registry."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.credential_service = ProviderCredentialService()
        self.registry: ProviderRegistry = get_registry()

    async def sync_project_providers(self, project_id: UUID | str) -> list[str]:
        """Sync all enabled providers for a project into the runtime registry.

        Returns list of registered provider IDs.
        """
        project_id_str = str(project_id)

        # Get enabled providers from database
        result = await self.db.execute(
            select(ModelProvider).where(
                ModelProvider.project_id == project_id_str,
                ModelProvider.enabled.is_(True),
                ModelProvider.status.in_([ProviderStatus.HEALTHY, ProviderStatus.UNKNOWN]),
            )
        )
        db_providers = result.scalars().all()

        registered = []
        for db_provider in db_providers:
            try:
                provider_id = await self._register_db_provider(db_provider)
                if provider_id:
                    registered.append(provider_id)
            except Exception as e:
                logger.error(
                    "Failed to register provider",
                    project_id=project_id_str,
                    provider_id=db_provider.provider_id,
                    error=str(e),
                )

        # Also sync models for each provider
        for db_provider in db_providers:
            await self._sync_provider_models(db_provider)

        logger.info("Synced providers for project", project_id=project_id_str, count=len(registered))
        return registered

    async def _register_db_provider(self, db_provider: ModelProvider) -> str | None:
        """Register a single database provider into the runtime registry."""
        # Get credential (API key)
        api_key = await self.credential_service.get_credential(
            self.db, db_provider.project_id, db_provider.provider_id
        )
        if not api_key:
            logger.warning(
                "No credential found for provider, skipping",
                project_id=db_provider.project_id,
                provider_id=db_provider.provider_id,
            )
            return None

        # Map ProviderKind to ProviderType
        provider_type = KIND_TO_PROVIDER_TYPE.get(db_provider.kind, ProviderType.OPENAI_COMPATIBLE)

        # Determine base URL
        base_url = db_provider.base_url or self._get_default_base_url(db_provider.kind)

        # Create runtime provider config
        runtime_config = ProviderConfig(
            id=f"{db_provider.project_id}_{db_provider.provider_id}",
            name=db_provider.name,
            type=provider_type,
            base_url=base_url,
            api_key=api_key,
            models=[],  # Will be populated by _sync_provider_models
            timeout=30.0,
            max_retries=3,
            weight=100,
            enabled=True,
            headers=db_provider.default_headers or {},
        )

        # Register in runtime registry
        self.registry.register(runtime_config)

        return runtime_config.id

    def _get_default_base_url(self, kind: ProviderKind) -> str:
        """Get default base URL for provider kind."""
        defaults = {
            ProviderKind.OPENAI_COMPATIBLE: "https://api.openai.com/v1",
            ProviderKind.ANTHROPIC: "https://api.anthropic.com/v1",
            ProviderKind.GEMINI: "https://generativelanguage.googleapis.com/v1beta",
            ProviderKind.AZURE_OPENAI: "",  # Must be configured per instance
            ProviderKind.BEDROCK: "",
            ProviderKind.VERTEX_AI: "",
            ProviderKind.HUGGINGFACE: "https://api-inference.huggingface.co/v1",
            ProviderKind.OLLAMA: "http://localhost:11434/v1",
            ProviderKind.LOCAL: "http://localhost:11434/v1",  # Ollama default
            ProviderKind.CUSTOM: "",
        }
        return defaults.get(kind, "")

    async def _sync_provider_models(self, db_provider: ModelProvider) -> None:
        """Sync models for a provider from database to runtime registry."""
        # Get models from database
        result = await self.db.execute(
            select(Model).where(
                Model.provider_id == db_provider.id,
                Model.status == ModelStatus.ACTIVE,
            )
        )
        db_models = result.scalars().all()

        if not db_models:
            return

        # Find the runtime provider instance
        runtime_provider_id = f"{db_provider.project_id}_{db_provider.provider_id}"
        instance = self.registry.get_provider_instance(runtime_provider_id)
        if not instance:
            return

        # Convert DB models to runtime ModelInfo
        runtime_models = []
        for db_model in db_models:
            caps = [ModelCapability(c) for c in db_model.capabilities]
            runtime_models.append(
                ModelInfo(
                    id=db_model.model_id,
                    name=db_model.name,
                    provider=instance.config.type,
                    capabilities=caps,
                    context_window=db_model.context_window,
                    max_output_tokens=db_model.max_output_tokens or 2048,
                    pricing={
                        "input_per_1m": float(db_model.input_price_per_1m_usd),
                        "output_per_1m": float(db_model.output_price_per_1m_usd),
                    },
                    metadata=db_model.model_metadata or {},
                )
            )

        # Update the provider config with models (need to re-register since config is frozen)
        new_config = ProviderConfig(
            id=instance.config.id,
            name=instance.config.name,
            type=instance.config.type,
            base_url=instance.config.base_url,
            api_key=instance.config.api_key,
            models=runtime_models,
            timeout=instance.config.timeout,
            max_retries=instance.config.max_retries,
            weight=instance.config.weight,
            enabled=instance.config.enabled,
            headers=instance.config.headers,
            extra=instance.config.extra,
        )
        self.registry.register(new_config)

        logger.debug(
            "Synced models for provider",
            provider_id=runtime_provider_id,
            model_count=len(runtime_models),
        )

    async def unregister_project_providers(self, project_id: UUID | str) -> None:
        """Remove all providers for a project from the runtime registry."""
        project_id_str = str(project_id)

        # Find and remove providers belonging to this project
        providers_to_remove = []
        for pid, instance in self.registry._providers.items():
            if pid.startswith(f"{project_id_str}_"):
                providers_to_remove.append(pid)

        for pid in providers_to_remove:
            instance = self.registry._providers.pop(pid, None)
            if instance:
                await instance.provider.close()
            self.registry._circuit_breakers.pop(pid, None)

        self.registry._rebuild_index()
        logger.info("Unregistered providers for project", project_id=project_id_str, count=len(providers_to_remove))


async def get_runtime_provider_service(db: AsyncSession) -> RuntimeProviderService:
    """Get or create the runtime provider service."""
    return RuntimeProviderService(db)