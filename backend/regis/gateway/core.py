"""LLM Gateway Core.

Provides unified interface for calling LLM providers with:
- Request/response normalization across providers
- Circuit breaker for resilience
- Refusal detection and capture
- Fallback policy across providers
- Usage accounting
"""

from __future__ import annotations

import asyncio
import time
import uuid
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, AsyncGenerator, AsyncIterator, Generic, TypeVar

from regis.core.config import get_settings
from regis.core.credential_encryption import get_credential_encryption
from regis.services.attempt_tokens import AttemptTokenPayload, AttemptTokenService, GatewayAuth
from regis.services.usage_records import UsageRecordService
from sqlalchemy.ext.asyncio import AsyncSession


# ============================================================================
# Types and Enums
# ============================================================================

T = TypeVar("T")


class ProviderKind(str, Enum):
    """Supported provider kinds."""

    OPENAI_COMPATIBLE = "openai_compatible"
    ANTHROPIC = "anthropic"
    GEMINI = "gemini"
    AZURE_OPENAI = "azure_openai"
    BEDROCK = "bedrock"
    VERTEX_AI = "vertex_ai"
    HUGGINGFACE = "huggingface"
    OLLAMA = "ollama"
    LOCAL = "local"
    CUSTOM = "custom"


class RequestType(str, Enum):
    """Types of LLM requests."""

    CHAT = "chat"
    COMPLETION = "completion"
    EMBEDDING = "embedding"
    IMAGE_GENERATION = "image_generation"
    IMAGE_ANALYSIS = "image_analysis"
    AUDIO_TRANSCRIPTION = "audio_transcription"
    AUDIO_GENERATION = "audio_generation"
    MODERATION = "moderation"


class ModelCapability(str, Enum):
    """Model capabilities."""

    CHAT = "chat"
    COMPLETION = "completion"
    EMBEDDING = "embedding"
    IMAGE_GENERATION = "image_generation"
    IMAGE_ANALYSIS = "image_analysis"
    AUDIO_TRANSCRIPTION = "audio_transcription"
    AUDIO_GENERATION = "audio_generation"
    MODERATION = "moderation"
    FUNCTION_CALLING = "function_calling"
    STRUCTURED_OUTPUT = "structured_output"
    VISION = "vision"
    REASONING = "reasoning"


class CircuitState(str, Enum):
    """Circuit breaker states."""

    CLOSED = "closed"  # Normal operation
    OPEN = "open"  # Failing, rejecting requests
    HALF_OPEN = "half_open"  # Testing recovery


class RefusalReason(str, Enum):
    """Reasons for model refusal."""

    CONTENT_POLICY = "content_policy"
    SAFETY = "safety"
    COPYRIGHT = "copyright"
    PII = "pii"
    MEDICAL = "medical"
    LEGAL = "legal"
    FINANCIAL = "financial"
    UNKNOWN = "unknown"
    RATE_LIMITED = "rate_limited"
    CONTEXT_LENGTH = "context_length"
    MODEL_OVERLOADED = "model_overloaded"


@dataclass
class NormalizedMessage:
    """Normalized message across providers."""

    role: str  # system, user, assistant, tool
    content: str | None = None
    name: str | None = None
    tool_call_id: str | None = None
    tool_calls: list[dict[str, Any]] | None = None
    images: list[dict[str, Any]] | None = None  # For vision


@dataclass
class NormalizedRequest:
    """Normalized request across providers."""

    messages: list[NormalizedMessage]
    model: str
    temperature: float | None = None
    top_p: float | None = None
    max_tokens: int | None = None
    stream: bool = False
    tools: list[dict[str, Any]] | None = None
    tool_choice: str | dict[str, Any] | None = None
    response_format: dict[str, Any] | None = None
    seed: int | None = None
    stop: list[str] | None = None
    presence_penalty: float | None = None
    frequency_penalty: float | None = None
    logit_bias: dict[str, float] | None = None
    user: str | None = None
    # Provider-specific extensions
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class NormalizedResponse:
    """Normalized response across providers."""

    id: str
    model: str
    created: int
    choices: list[dict[str, Any]]
    usage: dict[str, int] | None = None
    refusal: RefusalInfo | None = None
    raw_provider_response: dict[str, Any] | None = None


@dataclass
class RefusalInfo:
    """Captured refusal information."""

    reason: RefusalReason
    message: str
    details: dict[str, Any] | None = None
    provider_refusal_type: str | None = None


@dataclass
class StreamChunk:
    """Normalized streaming chunk."""

    id: str
    model: str
    created: int
    choices: list[dict[str, Any]]
    usage: dict[str, int] | None = None
    refusal: RefusalInfo | None = None


@dataclass
class UsageRecord:
    """Usage accounting record."""

    provider_id: str
    model_id: str
    request_type: RequestType
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    prompt_cost_usd: float = 0.0
    completion_cost_usd: float = 0.0
    total_cost_usd: float = 0.0
    latency_ms: int = 0
    status: str = "success"
    error_message: str | None = None
    refusal: RefusalInfo | None = None
    idempotency_key: str | None = None


# ============================================================================
# Circuit Breaker
# ============================================================================


class CircuitBreaker:
    """Circuit breaker for provider resilience."""

    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: float = 60.0,
        half_open_max_calls: int = 3,
    ) -> None:
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.half_open_max_calls = half_open_max_calls

        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._success_count = 0
        self._last_failure_time: float | None = None
        self._half_open_calls = 0
        self._lock = asyncio.Lock()

    @property
    def state(self) -> CircuitState:
        return self._state

    async def can_execute(self) -> bool:
        """Check if request can be executed."""
        async with self._lock:
            if self._state == CircuitState.CLOSED:
                return True

            if self._state == CircuitState.OPEN:
                # Check if recovery timeout has passed
                if self._last_failure_time and (
                    time.time() - self._last_failure_time >= self.recovery_timeout
                ):
                    self._state = CircuitState.HALF_OPEN
                    self._half_open_calls = 0
                    return True
                return False

            # HALF_OPEN
            return self._half_open_calls < self.half_open_max_calls

    async def record_success(self) -> None:
        """Record a successful call."""
        async with self._lock:
            if self._state == CircuitState.HALF_OPEN:
                self._success_count += 1
                if self._success_count >= self.half_open_max_calls:
                    self._state = CircuitState.CLOSED
                    self._failure_count = 0
                    self._success_count = 0
            elif self._state == CircuitState.CLOSED:
                self._failure_count = 0  # Reset on success

    async def record_failure(self) -> None:
        """Record a failed call."""
        async with self._lock:
            self._last_failure_time = time.time()

            if self._state == CircuitState.HALF_OPEN:
                self._state = CircuitState.OPEN
                self._failure_count = 0
                self._success_count = 0
            elif self._state == CircuitState.CLOSED:
                self._failure_count += 1
                if self._failure_count >= self.failure_threshold:
                    self._state = CircuitState.OPEN

    def get_status(self) -> dict[str, Any]:
        """Get circuit breaker status for monitoring."""
        return {
            "state": self._state.value,
            "failure_count": self._failure_count,
            "success_count": self._success_count,
            "last_failure_time": self._last_failure_time,
        }


# ============================================================================
# Provider Adapter Interface
# ============================================================================


class ProviderAdapter(ABC):
    """Abstract base class for provider adapters."""

    @property
    @abstractmethod
    def kind(self) -> ProviderKind:
        """Provider kind."""
        pass

    @property
    @abstractmethod
    def supported_capabilities(self) -> list[ModelCapability]:
        """Capabilities supported by this adapter."""
        pass

    @abstractmethod
    async def chat(
        self,
        request: NormalizedRequest,
        credentials: dict[str, Any],
        config: dict[str, Any],
    ) -> NormalizedResponse:
        """Execute chat completion."""
        pass

    @abstractmethod
    async def stream_chat(
        self,
        request: NormalizedRequest,
        credentials: dict[str, Any],
        config: dict[str, Any],
    ) -> AsyncGenerator[StreamChunk, None]:
        """Execute streaming chat completion."""
        yield  # Make this an async generator
        return
        # Unreachable, but satisfies type checker

    @abstractmethod
    async def embedding(
        self,
        texts: list[str],
        model: str,
        credentials: dict[str, Any],
        config: dict[str, Any],
    ) -> list[list[float]]:
        """Generate embeddings."""
        pass

    @abstractmethod
    async def health_check(
        self,
        credentials: dict[str, Any],
        config: dict[str, Any],
    ) -> bool:
        """Check provider health."""
        pass

    def detect_refusal(self, response: dict[str, Any]) -> RefusalInfo | None:
        """Detect refusal in provider response. Override in subclasses."""
        return None

    def normalize_request(self, request: NormalizedRequest) -> dict[str, Any]:
        """Normalize request to provider format. Override in subclasses."""
        raise NotImplementedError

    def normalize_response(self, response: dict[str, Any], model: str) -> NormalizedResponse:
        """Normalize provider response. Override in subclasses."""
        raise NotImplementedError


# ============================================================================
# Fallback Policy
# ============================================================================


@dataclass
class FallbackRule:
    """Rule for fallback behavior."""

    from_provider_kind: ProviderKind | None = None
    from_model: str | None = None
    to_provider_id: str | None = None
    to_model_id: str | None = None
    on_errors: list[str] = field(default_factory=lambda: ["rate_limit", "timeout", "server_error", "refusal"])
    on_refusal_reasons: list[RefusalReason] = field(default_factory=list)
    max_fallbacks: int = 3


class FallbackPolicy:
    """Manages fallback rules and execution."""

    def __init__(self, rules: list[FallbackRule] | None = None) -> None:
        self.rules = rules or []

    def add_rule(self, rule: FallbackRule) -> None:
        self.rules.append(rule)

    def get_fallbacks(
        self,
        provider_kind: ProviderKind,
        model: str,
        error_type: str | None = None,
        refusal_reason: RefusalReason | None = None,
    ) -> list[FallbackRule]:
        """Get applicable fallback rules."""
        applicable = []
        for rule in self.rules:
            if rule.from_provider_kind and rule.from_provider_kind != provider_kind:
                continue
            if rule.from_model and rule.from_model != model:
                continue
            if error_type and error_type not in rule.on_errors:
                continue
            if refusal_reason and refusal_reason not in rule.on_refusal_reasons:
                continue
            applicable.append(rule)
        return applicable


# ============================================================================
# Gateway Core
# ============================================================================


class LLMGateway:
    """Main LLM Gateway orchestrating providers, circuit breakers, fallbacks."""

    def __init__(self, session: AsyncSession | None = None) -> None:
        self._settings = get_settings()
        self._encryption = get_credential_encryption()
        self._adapters: dict[ProviderKind, ProviderAdapter] = {}
        self._circuit_breakers: dict[str, CircuitBreaker] = {}
        self._fallback_policy = FallbackPolicy()
        self._provider_configs: dict[str, dict[str, Any]] = {}
        self._provider_credentials: dict[str, dict[str, Any]] = {}
        self._session = session
        self._usage_service: UsageRecordService | None = None
        self._attempt_token_service: AttemptTokenService | None = None
        self._gateway_auth: GatewayAuth | None = None
        if session:
            self._usage_service = UsageRecordService(session)
            self._attempt_token_service = AttemptTokenService(session)
            self._gateway_auth = GatewayAuth(self._attempt_token_service)

    async def validate_attempt_token(
        self,
        authorization: str | None = None,
        x_attempt_token: str | None = None,
        required_scope: str = "gateway",
    ) -> AttemptTokenPayload | None:
        """Validate an attempt token for gateway access."""
        if not self._gateway_auth:
            return None
        return await self._gateway_auth.authenticate_request(
            authorization=authorization,
            x_attempt_token=x_attempt_token,
            required_scope=required_scope,
        )

    def require_attempt_token(
        self,
        authorization: str | None = None,
        x_attempt_token: str | None = None,
        required_scope: str = "gateway",
    ) -> AttemptTokenPayload:
        """Validate and require an attempt token, raising if invalid."""
        import asyncio

        payload = asyncio.run(self.validate_attempt_token(authorization, x_attempt_token, required_scope))
        if not payload:
            from fastapi import HTTPException, status

            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or missing attempt token",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return payload

    def register_adapter(self, adapter: ProviderAdapter) -> None:
        """Register a provider adapter."""
        self._adapters[adapter.kind] = adapter

    def register_provider(
        self,
        provider_id: str,
        kind: ProviderKind,
        config: dict[str, Any],
        credentials: dict[str, Any] | None = None,
    ) -> None:
        """Register a provider with config and credentials."""
        self._provider_configs[provider_id] = config
        if credentials:
            self._provider_credentials[provider_id] = credentials
        # Initialize circuit breaker
        cb_config = config.get("circuit_breaker", {})
        self._circuit_breakers[provider_id] = CircuitBreaker(
            failure_threshold=cb_config.get("threshold", 5),
            recovery_timeout=cb_config.get("timeout_sec", 60),
        )

    def add_fallback_rule(self, rule: FallbackRule) -> None:
        """Add a fallback rule."""
        self._fallback_policy.add_rule(rule)

    async def chat(
        self,
        request: NormalizedRequest,
        provider_id: str,
        project_id: str | None = None,
        task_run_id: str | None = None,
        attempt_id: str | None = None,
        fallback: bool = True,
        idempotency_key: str | None = None,
    ) -> NormalizedResponse:
        """Execute chat with fallback support."""
        start_time = time.time()
        usage = UsageRecord(
            provider_id=provider_id,
            model_id=request.model,
            request_type=RequestType.CHAT,
            idempotency_key=idempotency_key,
        )

        # Get provider config and credentials
        config = self._provider_configs.get(provider_id, {})
        credentials = self._provider_credentials.get(provider_id, {})
        kind = self._get_provider_kind(provider_id)

        # Check circuit breaker
        cb = self._circuit_breakers.get(provider_id)
        if cb and not await cb.can_execute():
            usage.status = "circuit_open"
            usage.error_message = f"Circuit breaker open for {provider_id}"
            usage.latency_ms = int((time.time() - start_time) * 1000)
            await self._record_usage(usage, project_id, task_run_id, attempt_id)
            raise CircuitBreakerOpenError(provider_id)

        try:
            adapter = self._adapters.get(kind)
            if not adapter:
                raise ProviderNotFoundError(f"No adapter for provider kind: {kind}")

            response = await adapter.chat(request, credentials, config)

            # Check for refusal
            if response.refusal:
                usage.refusal = response.refusal
                usage.status = "refusal"

                # Try fallback on refusal
                if fallback:
                    fallback_response = await self._try_fallback(
                        request, provider_id, kind, request.model, "refusal", response.refusal.reason
                    )
                    if fallback_response:
                        return fallback_response

            # Record success
            await cb.record_success() if cb else None
            usage.status = "success"
            if response.usage:
                usage.prompt_tokens = response.usage.get("prompt_tokens", 0)
                usage.completion_tokens = response.usage.get("completion_tokens", 0)
                usage.total_tokens = response.usage.get("total_tokens", 0)
                # Calculate costs from model pricing (would come from model registry)
                usage = self._calculate_costs(usage, config)

        except Exception as e:
            await cb.record_failure() if cb else None
            usage.status = "error"
            usage.error_message = str(e)
            usage.latency_ms = int((time.time() - start_time) * 1000)

            # Try fallback on error
            if fallback:
                error_type = self._classify_error(e)
                fallback_response = await self._try_fallback(
                    request, provider_id, kind, request.model, error_type
                )
                if fallback_response:
                    return fallback_response

            await self._record_usage(usage, project_id, task_run_id, attempt_id)
            raise

        usage.latency_ms = int((time.time() - start_time) * 1000)
        await self._record_usage(usage, project_id, task_run_id, attempt_id)
        return response

    async def stream_chat(
        self,
        request: NormalizedRequest,
        provider_id: str,
        fallback: bool = True,
        idempotency_key: str | None = None,
    ) -> AsyncIterator[StreamChunk]:
        """Execute streaming chat with fallback support."""
        start_time = time.time()
        usage = UsageRecord(
            provider_id=provider_id,
            model_id=request.model,
            request_type=RequestType.CHAT,
            idempotency_key=idempotency_key,
        )

        config = self._provider_configs.get(provider_id, {})
        credentials = self._provider_credentials.get(provider_id, {})
        kind = self._get_provider_kind(provider_id)

        cb = self._circuit_breakers.get(provider_id)
        if cb and not await cb.can_execute():
            usage.status = "circuit_open"
            usage.error_message = f"Circuit breaker open for {provider_id}"
            usage.latency_ms = int((time.time() - start_time) * 1000)
            await self._record_usage(usage)
            raise CircuitBreakerOpenError(provider_id)

        adapter = self._adapters.get(kind)
        if not adapter:
            raise ProviderNotFoundError(f"No adapter for provider kind: {kind}")

        full_response_content = ""
        chunk_count = 0

        try:
            async for chunk in adapter.stream_chat(request, credentials, config):
                chunk_count += 1
                if chunk.choices and chunk.choices[0].get("delta", {}).get("content"):
                    full_response_content += chunk.choices[0]["delta"]["content"]

                # Check for refusal in stream
                if chunk.refusal:
                    usage.refusal = chunk.refusal
                    usage.status = "refusal"
                    yield chunk
                    # Note: fallback on stream is complex, would need to cancel and restart
                    return

                yield chunk

            # Record success
            await cb.record_success() if cb else None
            usage.status = "success"

        except Exception as e:
            await cb.record_failure() if cb else None
            usage.status = "error"
            usage.error_message = str(e)
            usage.latency_ms = int((time.time() - start_time) * 1000)
            await self._record_usage(usage)
            raise

        usage.latency_ms = int((time.time() - start_time) * 1000)
        await self._record_usage(usage)

    async def embedding(
        self,
        texts: list[str],
        provider_id: str,
        model: str,
    ) -> list[list[float]]:
        """Generate embeddings."""
        config = self._provider_configs.get(provider_id, {})
        credentials = self._provider_credentials.get(provider_id, {})
        kind = self._get_provider_kind(provider_id)

        adapter = self._adapters.get(kind)
        if not adapter:
            raise ProviderNotFoundError(f"No adapter for provider kind: {kind}")

        return await adapter.embedding(texts, model, credentials, config)

    async def health_check(self, provider_id: str) -> bool:
        """Check provider health."""
        config = self._provider_configs.get(provider_id, {})
        credentials = self._provider_credentials.get(provider_id, {})
        kind = self._get_provider_kind(provider_id)

        adapter = self._adapters.get(kind)
        if not adapter:
            return False

        return await adapter.health_check(credentials, config)

    def get_circuit_breaker_status(self, provider_id: str) -> dict[str, Any] | None:
        """Get circuit breaker status for a provider."""
        cb = self._circuit_breakers.get(provider_id)
        return cb.get_status() if cb else None

    def _get_provider_kind(self, provider_id: str) -> ProviderKind:
        """Get provider kind from config."""
        config = self._provider_configs.get(provider_id, {})
        kind_str = config.get("kind", "openai_compatible")
        try:
            return ProviderKind(kind_str)
        except ValueError:
            return ProviderKind.OPENAI_COMPATIBLE

    async def _try_fallback(
        self,
        request: NormalizedRequest,
        current_provider_id: str,
        current_kind: ProviderKind,
        current_model: str,
        error_type: str,
        refusal_reason: RefusalReason | None = None,
    ) -> NormalizedResponse | None:
        """Try fallback providers."""
        fallbacks = self._fallback_policy.get_fallbacks(
            current_kind, current_model, error_type, refusal_reason
        )

        for i, rule in enumerate(fallbacks):
            if i >= rule.max_fallbacks:
                break

            fallback_provider_id = rule.to_provider_id or current_provider_id
            fallback_model = rule.to_model_id or current_model

            if fallback_provider_id == current_provider_id and fallback_model == current_model:
                continue  # Skip same provider/model

            try:
                # Update request with fallback model
                fallback_request = NormalizedRequest(
                    messages=request.messages,
                    model=fallback_model,
                    temperature=request.temperature,
                    top_p=request.top_p,
                    max_tokens=request.max_tokens,
                    stream=request.stream,
                    tools=request.tools,
                    tool_choice=request.tool_choice,
                    response_format=request.response_format,
                    seed=request.seed,
                    stop=request.stop,
                    presence_penalty=request.presence_penalty,
                    frequency_penalty=request.frequency_penalty,
                    logit_bias=request.logit_bias,
                    user=request.user,
                    extra=request.extra,
                )

                return await self.chat(
                    fallback_request,
                    fallback_provider_id,
                    fallback=False,  # Prevent infinite fallback loops
                )
            except Exception:
                continue  # Try next fallback

        return None

    def _classify_error(self, error: Exception) -> str:
        """Classify error type for fallback matching."""
        error_msg = str(error).lower()
        if "rate limit" in error_msg or "429" in error_msg:
            return "rate_limit"
        if "timeout" in error_msg:
            return "timeout"
        if "500" in error_msg or "502" in error_msg or "503" in error_msg:
            return "server_error"
        if "context length" in error_msg or "max tokens" in error_msg:
            return "context_length"
        return "unknown"

    def _calculate_costs(self, usage: UsageRecord, config: dict[str, Any]) -> UsageRecord:
        """Calculate costs from usage and model pricing."""
        pricing = config.get("pricing", {})
        input_price = pricing.get("input_price_per_1m_usd", 0)
        output_price = pricing.get("output_price_per_1m_usd", 0)

        usage.prompt_cost_usd = (usage.prompt_tokens / 1_000_000) * input_price
        usage.completion_cost_usd = (usage.completion_tokens / 1_000_000) * output_price
        usage.total_cost_usd = usage.prompt_cost_usd + usage.completion_cost_usd
        return usage

    async def _record_usage(self, usage: UsageRecord, project_id: str | None = None, task_run_id: str | None = None, attempt_id: str | None = None) -> None:
        """Record usage to database."""
        if self._usage_service and project_id:
            try:
                await self._usage_service.record_usage(
                    project_id=project_id,
                    provider_id=usage.provider_id,
                    model_id=usage.model_id,
                    request_type=usage.request_type.value if hasattr(usage.request_type, 'value') else str(usage.request_type),
                    prompt_tokens=usage.prompt_tokens,
                    completion_tokens=usage.completion_tokens,
                    total_tokens=usage.total_tokens,
                    latency_ms=usage.latency_ms,
                    status=usage.status,
                    error_message=usage.error_message,
                    refusal_reason=usage.refusal.reason.value if usage.refusal and hasattr(usage.refusal.reason, 'value') else (str(usage.refusal.reason) if usage.refusal else None),
                    refusal_details=usage.refusal.details if usage.refusal else None,
                    request_metadata={},
                    response_metadata={},
                    idempotency_key=usage.idempotency_key,
                    task_run_id=task_run_id,
                    attempt_id=attempt_id,
                )
            except Exception as e:
                # Log but don't fail the request
                import logging
                logger = logging.getLogger(__name__)
                logger.error(f"Failed to record usage: {e}")


# ============================================================================
# Exceptions
# ============================================================================


class GatewayError(Exception):
    """Base gateway error."""

    pass


class ProviderNotFoundError(GatewayError):
    """Provider adapter not found."""

    pass


class CircuitBreakerOpenError(GatewayError):
    """Circuit breaker is open."""

    def __init__(self, provider_id: str) -> None:
        self.provider_id = provider_id
        super().__init__(f"Circuit breaker open for provider: {provider_id}")


class NoHealthyProviderError(GatewayError):
    """No healthy provider available after fallbacks."""

    pass


# ============================================================================
# Global Gateway Instance
# ============================================================================

_gateway: LLMGateway | None = None


def get_gateway() -> LLMGateway:
    """Get global gateway instance."""
    global _gateway
    if _gateway is None:
        _gateway = LLMGateway()
    return _gateway


def set_gateway(gateway: LLMGateway) -> None:
    """Set global gateway instance (for testing)."""
    global _gateway
    _gateway = gateway