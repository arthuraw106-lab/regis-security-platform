"""Provider registry and factory.

Manages provider instances, model routing, load balancing, and failover.
"""

from __future__ import annotations

import asyncio
import random
import time
from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING

from regis.core.config import get_settings
from regis.providers import (
    ModelCapability,
    ModelInfo,
    Provider,
    ProviderConfig,
    ProviderType,
)
from regis.providers.ninerouter import NineRouterProvider
from regis.providers.openai_compat import OpenAICompatibleProvider
from regis.providers.stub import StubProvider
from regis.providers.anthropic import AnthropicAdapter
from regis.providers.openai import OpenAIAdapter
from regis.providers.gemini import GeminiAdapter

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession
    from regis.services.provider_credentials import ProviderCredentialService


@dataclass(slots=True)
class ProviderInstance:
    """Wrapper for a provider instance with health tracking."""

    provider: Provider
    config: ProviderConfig
    healthy: bool = True
    last_check: float = 0
    consecutive_failures: int = 0
    total_requests: int = 0
    total_latency_ms: float = 0.0


class CircuitBreaker:
    """Simple circuit breaker for provider health."""

    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: float = 30.0,
        half_open_requests: int = 3,
    ):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.half_open_requests = half_open_requests
        self._failures = 0
        self._last_failure: float = 0
        self._state = "closed"  # closed, open, half_open
        self._half_open_successes = 0

    @property
    def state(self) -> str:
        if self._state == "open" and time.time() - self._last_failure > self.recovery_timeout:
            self._state = "half_open"
            self._half_open_successes = 0
        return self._state

    def record_success(self) -> None:
        if self._state == "half_open":
            self._half_open_successes += 1
            if self._half_open_successes >= self.half_open_requests:
                self._state = "closed"
                self._failures = 0
        elif self._state == "closed":
            self._failures = 0

    def record_failure(self) -> None:
        self._failures += 1
        self._last_failure = time.time()
        if self._failures >= self.failure_threshold:
            self._state = "open"

    def is_available(self) -> bool:
        return self.state != "open"


class ProviderRegistry:
    """Registry for managing multiple providers with routing."""

    def __init__(self):
        self._providers: dict[str, ProviderInstance] = {}
        self._models_index: dict[str, list[str]] = defaultdict(list)  # model_id -> provider_ids
        self._circuit_breakers: dict[str, CircuitBreaker] = {}
        self._lock = asyncio.Lock()

    def register(self, config: ProviderConfig) -> Provider:
        """Create and register a provider instance."""
        provider = self._create_provider(config)
        instance = ProviderInstance(provider=provider, config=config)
        self._providers[config.id] = instance
        self._circuit_breakers[config.id] = CircuitBreaker()
        self._rebuild_index()
        return provider

    def _create_provider(self, config: ProviderConfig) -> Provider:
        if config.type == ProviderType.NINEROUTER:
            return NineRouterProvider(config)
        if config.type == ProviderType.CUSTOM and config.id == "stub":
            return StubProvider(config)
        if config.type == ProviderType.ANTHROPIC:
            return AnthropicAdapter(config)
        if config.type == ProviderType.OPENAI:
            return OpenAIAdapter(config)
        if config.type == ProviderType.GEMINI:
            return GeminiAdapter(config)
        if config.type in (ProviderType.OPENAI_COMPATIBLE, ProviderType.CUSTOM):
            return OpenAICompatibleProvider(config)
        raise ValueError(f"Unknown provider type: {config.type}")

    def _rebuild_index(self) -> None:
        self._models_index.clear()
        for pid, instance in self._providers.items():
            for model in instance.config.models:
                self._models_index[model.id].append(pid)

    def get_provider(self, provider_id: str) -> Provider | None:
        instance = self._providers.get(provider_id)
        return instance.provider if instance else None

    def get_provider_instance(self, provider_id: str) -> ProviderInstance | None:
        return self._providers.get(provider_id)

    def list_providers(self, enabled_only: bool = True) -> list[ProviderInstance]:
        providers = list(self._providers.values())
        if enabled_only:
            providers = [p for p in providers if p.config.enabled]
        return providers

    def get_providers_for_model(self, model_id: str, healthy_only: bool = True) -> list[ProviderInstance]:
        """Get providers that serve a specific model, sorted by weight."""
        provider_ids = self._models_index.get(model_id, [])
        instances = [self._providers[pid] for pid in provider_ids if pid in self._providers]

        if healthy_only:
            instances = [
                p for p in instances
                if p.healthy and self._circuit_breakers[p.config.id].is_available()
            ]

        # Sort by weight (higher weight = more preferred)
        instances.sort(key=lambda p: p.config.weight, reverse=True)
        return instances

    async def select_provider(
        self,
        model_id: str,
        strategy: str = "weighted",
    ) -> ProviderInstance | None:
        """Select a provider for a model using the given strategy."""
        async with self._lock:
            providers = self.get_providers_for_model(model_id, healthy_only=True)
            if not providers:
                return None

            if strategy == "weighted":
                return self._weighted_random(providers)
            if strategy == "round_robin":
                return self._round_robin(providers)
            if strategy == "least_latency":
                return self._least_latency(providers)
            if strategy == "priority":
                return providers[0]  # Already sorted by weight
            return providers[0]

    def _weighted_random(self, providers: list[ProviderInstance]) -> ProviderInstance:
        total_weight = sum(p.config.weight for p in providers)
        r = random.uniform(0, total_weight)
        cumulative = 0
        for p in providers:
            cumulative += p.config.weight
            if r <= cumulative:
                return p
        return providers[-1]

    def _round_robin(self, providers: list[ProviderInstance]) -> ProviderInstance:
        # Simple round-robin: pick the one with least requests
        return min(providers, key=lambda p: p.total_requests)

    def _least_latency(self, providers: list[ProviderInstance]) -> ProviderInstance:
        # Pick provider with lowest average latency
        def avg_latency(p: ProviderInstance) -> float:
            if p.total_requests == 0:
                return float("inf")
            return p.total_latency_ms / p.total_requests
        return min(providers, key=avg_latency)

    def record_request(
        self,
        provider_id: str,
        latency_ms: float,
        success: bool,
    ) -> None:
        """Record request outcome for load balancing and circuit breaking."""
        instance = self._providers.get(provider_id)
        breaker = self._circuit_breakers.get(provider_id)
        if not instance or not breaker:
            return

        instance.total_requests += 1
        instance.total_latency_ms += latency_ms

        if success:
            instance.consecutive_failures = 0
            instance.healthy = True
            breaker.record_success()
        else:
            instance.consecutive_failures += 1
            breaker.record_failure()
            if instance.consecutive_failures >= 3:
                instance.healthy = False

    async def health_check_all(self) -> dict[str, bool]:
        """Check health of all providers."""
        results = {}
        for pid, instance in self._providers.items():
            try:
                healthy = await instance.provider.health_check()
                instance.healthy = healthy
                instance.last_check = time.time()
                if healthy:
                    self._circuit_breakers[pid].record_success()
                else:
                    self._circuit_breakers[pid].record_failure()
                results[pid] = healthy
            except Exception:
                instance.healthy = False
                instance.last_check = time.time()
                self._circuit_breakers[pid].record_failure()
                results[pid] = False
        return results

    async def close_all(self) -> None:
        """Close all provider connections."""
        for instance in self._providers.values():
            await instance.provider.close()

    async def register_from_credentials(
        self,
        db: AsyncSession,
        credential_service: ProviderCredentialService,
        project_id: str,
    ) -> list[Provider]:
        """Register providers using encrypted credentials from the database."""
        credentials = await credential_service.list_credentials(db, project_id)
        registered = []
        
        for cred in credentials:
            # Decrypt the API key
            api_key = await credential_service.get_credential(
                db, project_id, cred.provider_id, cred.label
            )
            if not api_key:
                continue
            
            # Create provider config with decrypted API key
            # Note: We need to know the provider type. For now, assume based on provider_id.
            provider_type = self._infer_provider_type(cred.provider_id)
            if provider_type is None:
                continue
            
            # We need to fetch models - for now create a basic config
            # In production, you'd fetch models from the provider or have them pre-configured
            config = ProviderConfig(
                id=f"{project_id}_{cred.provider_id}_{cred.label or 'default'}",
                name=cred.provider_id,
                type=provider_type,
                base_url="",  # Will use default
                api_key=api_key,
                models=[],  # Will be fetched on first use
                timeout=60.0,
                max_retries=3,
                weight=100,
                enabled=True,
            )
            provider = self.register(config)
            registered.append(provider)
        
        return registered

    def _infer_provider_type(self, provider_id: str) -> ProviderType | None:
        """Infer provider type from provider_id."""
        provider_id_lower = provider_id.lower()
        if "anthropic" in provider_id_lower or "claude" in provider_id_lower:
            return ProviderType.ANTHROPIC
        if "openai" in provider_id_lower or "gpt" in provider_id_lower:
            return ProviderType.OPENAI
        if "gemini" in provider_id_lower or "google" in provider_id_lower:
            return ProviderType.GEMINI
        if "9router" in provider_id_lower:
            return ProviderType.NINEROUTER
        return None


# Global registry instance
_registry: ProviderRegistry | None = None


def get_registry() -> ProviderRegistry:
    global _registry
    if _registry is None:
        _registry = ProviderRegistry()
    return _registry


async def initialize_providers() -> ProviderRegistry:
    """Initialize providers from configuration."""
    registry = get_registry()
    settings = get_settings()
    provider_settings = settings.provider

    # Register 9router if configured
    if provider_settings.ninerouter_enabled and provider_settings.ninerouter_base_url:
        config = ProviderConfig(
            id="ninerouter",
            name="9router",
            type=ProviderType.NINEROUTER,
            base_url=provider_settings.ninerouter_base_url,
            api_key=provider_settings.ninerouter_api_key,
            timeout=provider_settings.ninerouter_timeout,
            max_retries=provider_settings.ninerouter_max_retries,
            weight=provider_settings.ninerouter_weight,
            enabled=provider_settings.ninerouter_enabled,
        )
        # Fetch models from 9router
        provider = NineRouterProvider(config)
        try:
            models = await provider.list_models()
            # Create new config with models (ProviderConfig is frozen)
            config = ProviderConfig(
                id=config.id,
                name=config.name,
                type=config.type,
                base_url=config.base_url,
                api_key=config.api_key,
                models=models,
                timeout=config.timeout,
                max_retries=config.max_retries,
                weight=config.weight,
                enabled=config.enabled,
                headers=config.headers,
                extra=config.extra,
            )
            import logging
            logging.getLogger(__name__).info(f"9router: fetched {len(models)} models")
        except Exception as e:
            import logging
            logging.getLogger(__name__).warning(f"9router: failed to fetch models: {e}")
        registry.register(config)

    # Register stub provider if enabled
    if provider_settings.stub_enabled:
        config = ProviderConfig(
            id="stub",
            name="Stub",
            type=ProviderType.CUSTOM,
            base_url="http://localhost",
            api_key="",
            models=[
                ModelInfo(
                    id="stub-model",
                    name="Stub Model",
                    provider=ProviderType.CUSTOM,
                    capabilities=[ModelCapability.CHAT],
                    context_window=4096,
                    max_output_tokens=2048,
                    pricing={"input_per_1m": 0.0, "output_per_1m": 0.0},
                ),
                ModelInfo(
                    id="nvidia/nvidia/nemotron-3-ultra-550b-a55b",
                    name="Nemotron 3 Ultra",
                    provider=ProviderType.CUSTOM,
                    capabilities=[ModelCapability.CHAT],
                    context_window=4096,
                    max_output_tokens=2048,
                    pricing={"input_per_1m": 1.0, "output_per_1m": 3.0},
                ),
            ],
            timeout=provider_settings.timeout,
            max_retries=provider_settings.max_retries,
            weight=200,
            enabled=True,
        )
        registry.register(config)

    # Register additional OpenAI-compatible providers
    for i, p in enumerate(provider_settings.openai_compatible):
        if not p.enabled:
            continue
        config = ProviderConfig(
            id=p.id or f"openai_compat_{i}",
            name=p.name,
            type=ProviderType.OPENAI_COMPATIBLE,
            base_url=p.base_url,
            api_key=p.api_key,
            timeout=p.timeout,
            max_retries=p.max_retries,
            weight=p.weight,
            enabled=p.enabled,
            headers=p.headers,
            extra=p.extra,
        )
        registry.register(config)

    return registry