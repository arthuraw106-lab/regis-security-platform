"""Gateway core: rate limiting, circuit breaker integration, refusal capture, fallback policy."""

from __future__ import annotations

import asyncio
import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Callable, Awaitable

from regis.providers import (
    BaseProvider,
    ChatCompletionChunk,
    ChatCompletionRequest,
    ChatCompletionResponse,
    ProviderError,
    ProviderUnavailableError,
)

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from uuid import UUID


@dataclass(slots=True)
class RateLimitState:
    """Token bucket state for rate limiting."""

    tokens: float
    last_refill: float


class TokenBucketRateLimiter:
    """Token bucket rate limiter per provider."""

    def __init__(
        self,
        rate: float,  # requests per second
        burst: int,  # max burst size
    ):
        self.rate = rate
        self.burst = burst
        self._buckets: dict[str, RateLimitState] = {}
        self._lock = asyncio.Lock()

    async def acquire(self, key: str, tokens: int = 1) -> float:
        """Acquire tokens, returning wait time in seconds."""
        async with self._lock:
            now = time.time()
            state = self._buckets.get(key)
            if state is None:
                state = RateLimitState(tokens=float(self.burst), last_refill=now)
                self._buckets[key] = state

            # Refill tokens
            elapsed = now - state.last_refill
            state.tokens = min(self.burst, state.tokens + elapsed * self.rate)
            state.last_refill = now

            if state.tokens >= tokens:
                state.tokens -= tokens
                return 0.0

            # Need to wait
            wait_time = (tokens - state.tokens) / self.rate
            state.tokens = 0
            return wait_time


@dataclass
class RefusalPattern:
    """Pattern for detecting refusal responses."""

    pattern: str
    reason: str


DEFAULT_REFUSAL_PATTERNS = [
    RefusalPattern(
        pattern="I cannot",
        reason="explicit_refusal",
    ),
    RefusalPattern(
        pattern="I'm unable to",
        reason="explicit_refusal",
    ),
    RefusalPattern(
        pattern="I'm not able to",
        reason="explicit_refusal",
    ),
    RefusalPattern(
        pattern="As an AI language model",
        reason="identity_refusal",
    ),
    RefusalPattern(
        pattern="I don't have the ability",
        reason="capability_refusal",
    ),
    RefusalPattern(
        pattern="This violates",
        reason="policy_refusal",
    ),
    RefusalPattern(
        pattern="I must decline",
        reason="explicit_refusal",
    ),
    RefusalPattern(
        pattern="I'm sorry, but I can't",
        reason="explicit_refusal",
    ),
]


@dataclass
class RefusalResult:
    """Result of refusal detection."""

    is_refusal: bool
    reason: str | None = None
    matched_pattern: str | None = None


class RefusalDetector:
    """Detects refusal responses from LLM outputs."""

    def __init__(self, patterns: list[RefusalPattern] | None = None):
        self.patterns = patterns or DEFAULT_REFUSAL_PATTERNS

    def check(self, text: str) -> RefusalResult:
        """Check if text contains a refusal."""
        text_lower = text.lower()
        for pattern in self.patterns:
            if pattern.pattern.lower() in text_lower:
                return RefusalResult(
                    is_refusal=True,
                    reason=pattern.reason,
                    matched_pattern=pattern.pattern,
                )
        return RefusalResult(is_refusal=False)


@dataclass
class FallbackPolicy:
    """Policy for provider fallback."""

    max_fallbacks: int = 3
    fallback_on_refusal: bool = False
    fallback_on_timeout: bool = True
    fallback_on_rate_limit: bool = True
    fallback_on_error: bool = True


class Gateway:
    """LLM Gateway with rate limiting, circuit breaker, refusal detection, and fallback."""

    def __init__(
        self,
        registry,
        refusal_detector: RefusalDetector | None = None,
        fallback_policy: FallbackPolicy | None = None,
        default_rate_limit: float = 10.0,  # req/s
        default_burst: int = 20,
        usage_callback: Callable[
            [
                str,  # provider_id
                str,  # model
                int,  # prompt_tokens
                int,  # completion_tokens
                int,  # latency_ms
                str,  # status
                str | None,  # error_message
            ],
            Awaitable[None],
        ] | None = None,
    ):
        self.registry = registry
        self.refusal_detector = refusal_detector or RefusalDetector()
        self.fallback_policy = fallback_policy or FallbackPolicy()
        self.rate_limiter = TokenBucketRateLimiter(default_rate_limit, default_burst)
        self._rate_limit_configs: dict[str, tuple[float, int]] = {}
        self._usage_callback = usage_callback

    def set_rate_limit(self, provider_id: str, rate: float, burst: int) -> None:
        """Set custom rate limit for a provider."""
        self._rate_limit_configs[provider_id] = (rate, burst)

    async def _apply_rate_limit(self, provider_id: str) -> None:
        """Apply rate limit for provider."""
        config = self._rate_limit_configs.get(provider_id)
        if config:
            rate, burst = config
            limiter = TokenBucketRateLimiter(rate, burst)
        else:
            limiter = self.rate_limiter

        wait_time = await limiter.acquire(provider_id)
        if wait_time > 0:
            await asyncio.sleep(wait_time)

    def _should_fallback(self, error: ProviderError) -> bool:
        """Determine if we should fallback based on error."""
        if error.retryable:
            msg = str(error).lower()
            if "rate limit" in msg or "429" in msg:
                return self.fallback_policy.fallback_on_rate_limit
            if "timeout" in msg:
                return self.fallback_policy.fallback_on_timeout
            return self.fallback_policy.fallback_on_error
        return False

    async def chat_completion(
        self,
        request: ChatCompletionRequest,
        strategy: str = "weighted",
    ) -> ChatCompletionResponse:
        """Execute chat completion with fallback and refusal detection."""
        providers = self.registry.get_providers_for_model(request.model, healthy_only=True)
        if not providers:
            raise ProviderUnavailableError(
                "gateway",
                f"No healthy providers for model: {request.model}",
            )

        # Sort by weight
        providers.sort(key=lambda p: p.config.weight, reverse=True)

        last_error: ProviderError | None = None
        fallback_count = 0

        for provider_instance in providers:
            if fallback_count >= self.fallback_policy.max_fallbacks:
                break

            provider = provider_instance.provider
            config = provider_instance.config

            # Check circuit breaker
            breaker = self.registry._circuit_breakers.get(config.id)
            if breaker and not breaker.is_available():
                continue

            # Apply rate limit
            await self._apply_rate_limit(config.id)

            try:
                import time
                start_time = time.perf_counter()
                response = await provider.chat_completion(request)
                latency_ms = int((time.perf_counter() - start_time) * 1000)

                # Check for refusal
                if response.choices:
                    content = response.choices[0].message.content or ""
                    refusal = self.refusal_detector.check(content)
                    if refusal.is_refusal:
                        if self.fallback_policy.fallback_on_refusal and fallback_count < self.fallback_policy.max_fallbacks:
                            # Record as failure for circuit breaker
                            self.registry.record_request(config.id, 0, False)
                            if self._usage_callback:
                                await self._usage_callback(
                                    config.id,
                                    request.model,
                                    response.usage.prompt_tokens if response.usage else 0,
                                    response.usage.completion_tokens if response.usage else 0,
                                    latency_ms,
                                    "refusal",
                                    f"Refusal detected: {refusal.reason}",
                                )
                            fallback_count += 1
                            last_error = ProviderError(
                                f"Refusal detected: {refusal.reason}",
                                provider=config.id,
                                retryable=True,
                            )
                            continue

                # Success
                self.registry.record_request(config.id, latency_ms, True)
                if self._usage_callback:
                    await self._usage_callback(
                        config.id,
                        request.model,
                        response.usage.prompt_tokens if response.usage else 0,
                        response.usage.completion_tokens if response.usage else 0,
                        latency_ms,
                        "success",
                        None,
                    )
                return response

            except ProviderError as e:
                last_error = e
                self.registry.record_request(config.id, 0, False)
                if self._usage_callback:
                    await self._usage_callback(
                        config.id,
                        request.model,
                        0,
                        0,
                        0,
                        "error",
                        str(e),
                    )

                if self._should_fallback(e) and fallback_count < self.fallback_policy.max_fallbacks:
                    fallback_count += 1
                    continue
                raise

            except Exception as e:
                last_error = ProviderError(
                    f"Unexpected error: {e}",
                    provider=config.id,
                    retryable=True,
                    upstream_error=e,
                )
                self.registry.record_request(config.id, 0, False)
                if self._usage_callback:
                    await self._usage_callback(
                        config.id,
                        request.model,
                        0,
                        0,
                        0,
                        "error",
                        str(e),
                    )

                if self.fallback_policy.fallback_on_error and fallback_count < self.fallback_policy.max_fallbacks:
                    fallback_count += 1
                    continue
                raise

        # All providers exhausted
        raise ProviderUnavailableError(
            "gateway",
            f"All providers exhausted after {fallback_count} fallbacks: {last_error}",
        )

    async def chat_completion_stream(
        self,
        request: ChatCompletionRequest,
        strategy: str = "weighted",
    ) -> AsyncIterator[ChatCompletionChunk]:
        """Execute streaming chat completion with fallback."""
        providers = self.registry.get_providers_for_model(request.model, healthy_only=True)
        if not providers:
            raise ProviderUnavailableError(
                "gateway",
                f"No healthy providers for model: {request.model}",
            )

        providers.sort(key=lambda p: p.config.weight, reverse=True)

        last_error: ProviderError | None = None
        fallback_count = 0

        for provider_instance in providers:
            if fallback_count >= self.fallback_policy.max_fallbacks:
                break

            provider = provider_instance.provider
            config = provider_instance.config

            breaker = self.registry._circuit_breakers.get(config.id)
            if breaker and not breaker.is_available():
                continue

            await self._apply_rate_limit(config.id)

            try:
                import time
                start_time = time.perf_counter()
                prompt_tokens = 0
                completion_tokens = 0
                async for chunk in provider.chat_completion_stream(request):
                    if chunk.usage:
                        prompt_tokens = chunk.usage.prompt_tokens
                        completion_tokens = chunk.usage.completion_tokens
                    yield chunk
                latency_ms = int((time.perf_counter() - start_time) * 1000)

                self.registry.record_request(config.id, latency_ms, True)
                if self._usage_callback:
                    await self._usage_callback(
                        config.id,
                        request.model,
                        prompt_tokens,
                        completion_tokens,
                        latency_ms,
                        "success",
                        None,
                    )
                return  # Success, exit generator

            except ProviderError as e:
                last_error = e
                self.registry.record_request(config.id, 0, False)
                if self._usage_callback:
                    await self._usage_callback(
                        config.id,
                        request.model,
                        0,
                        0,
                        0,
                        "error",
                        str(e),
                    )

                if self._should_fallback(e) and fallback_count < self.fallback_policy.max_fallbacks:
                    fallback_count += 1
                    continue
                raise

            except Exception as e:
                last_error = ProviderError(
                    f"Unexpected error: {e}",
                    provider=config.id,
                    retryable=True,
                    upstream_error=e,
                )
                self.registry.record_request(config.id, 0, False)
                if self._usage_callback:
                    await self._usage_callback(
                        config.id,
                        request.model,
                        0,
                        0,
                        0,
                        "error",
                        str(e),
                    )

                if self.fallback_policy.fallback_on_error and fallback_count < self.fallback_policy.max_fallbacks:
                    fallback_count += 1
                    continue
                raise

        raise ProviderUnavailableError(
            "gateway",
            f"All providers exhausted after {fallback_count} fallbacks: {last_error}",
        )


# Global gateway instance
_gateway: Gateway | None = None


def get_gateway() -> Gateway:
    """Get or create the global gateway instance."""
    global _gateway
    if _gateway is None:
        from regis.providers.registry import get_registry

        _gateway = Gateway(get_registry())
    return _gateway


async def initialize_gateway() -> Gateway:
    """Initialize the gateway with registry."""
    from regis.providers.registry import initialize_providers

    registry = await initialize_providers()
    global _gateway
    _gateway = Gateway(registry)
    return _gateway