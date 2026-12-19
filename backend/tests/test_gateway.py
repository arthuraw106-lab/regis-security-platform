"""Tests for the LLM Gateway."""

from __future__ import annotations

import pytest

from regis.providers import (
    ChatCompletionRequest,
    ChatMessage,
    ProviderConfig,
    ProviderType,
    ModelInfo,
    ModelCapability,
    FallbackPolicy,
    RefusalDetector,
    RefusalResult,
    TokenBucketRateLimiter,
    ProviderError,
)
from regis.providers.registry import ProviderRegistry, ProviderInstance, CircuitBreaker
from regis.providers.gateway import Gateway


class MockProvider:
    """Mock provider for testing."""

    def __init__(self, config: ProviderConfig, should_fail: bool = False, response_text: str = "Hello"):
        self.config = config
        self.should_fail = should_fail
        self.response_text = response_text
        self.call_count = 0

    async def chat_completion(self, request: ChatCompletionRequest):
        self.call_count += 1
        if self.should_fail:
            raise ProviderError("Simulated failure", provider=self.config.id, retryable=True)
        
        from regis.providers import ChatCompletionResponse, Choice, Usage
        return ChatCompletionResponse(
            id="test-id",
            created=1234567890,
            model=request.model,
            choices=[Choice(index=0, message=ChatMessage(role="assistant", content=self.response_text), finish_reason="stop")],
            usage=Usage(prompt_tokens=10, completion_tokens=5, total_tokens=15),
        )

    async def chat_completion_stream(self, request: ChatCompletionRequest):
        self.call_count += 1
        if self.should_fail:
            raise ProviderError("Simulated failure", provider=self.config.id, retryable=True)
        
        from regis.providers import ChatCompletionChunk
        yield ChatCompletionChunk(
            id="test-id",
            created=1234567890,
            model=request.model,
            choices=[{"index": 0, "delta": {"content": self.response_text}, "finish_reason": "stop"}],
        )

    async def list_models(self):
        return []

    async def health_check(self):
        return True

    async def close(self):
        pass


@pytest.mark.asyncio
async def test_refusal_detector():
    """Test refusal detection."""
    detector = RefusalDetector()
    
    # Should detect refusal
    result = detector.check("I cannot help with that request.")
    assert result.is_refusal
    assert result.reason == "explicit_refusal"
    
    # Should not detect refusal
    result = detector.check("Sure, I can help with that!")
    assert not result.is_refusal


@pytest.mark.asyncio
async def test_fallback_on_error():
    """Test fallback to next provider on error."""
    registry = ProviderRegistry()
    
    # Register first provider (fails)
    config1 = ProviderConfig(
        id="provider1",
        name="Provider 1",
        type=ProviderType.CUSTOM,
        base_url="http://localhost",
        api_key="",
        models=[ModelInfo(id="test-model", name="Test", provider=ProviderType.CUSTOM, capabilities=[ModelCapability.CHAT])],
        weight=100,
    )
    instance1 = ProviderInstance(provider=MockProvider(config1, should_fail=True), config=config1, healthy=True)
    registry._providers["provider1"] = instance1
    registry._circuit_breakers["provider1"] = CircuitBreaker()
    
    # Register second provider (succeeds)
    config2 = ProviderConfig(
        id="provider2",
        name="Provider 2",
        type=ProviderType.CUSTOM,
        base_url="http://localhost",
        api_key="",
        models=[ModelInfo(id="test-model", name="Test", provider=ProviderType.CUSTOM, capabilities=[ModelCapability.CHAT])],
        weight=50,
    )
    instance2 = ProviderInstance(provider=MockProvider(config2, should_fail=False, response_text="Success from provider 2"), config=config2, healthy=True)
    registry._providers["provider2"] = instance2
    registry._circuit_breakers["provider2"] = CircuitBreaker()
    
    registry._rebuild_index()
    
    gateway = Gateway(registry, fallback_policy=FallbackPolicy(max_fallbacks=2, fallback_on_error=True))
    
    request = ChatCompletionRequest(
        model="test-model",
        messages=[ChatMessage(role="user", content="Hello")],
    )
    
    response = await gateway.chat_completion(request)
    assert response.choices[0].message.content == "Success from provider 2"


@pytest.mark.asyncio
async def test_fallback_on_refusal():
    """Test fallback when refusal detected."""
    registry = ProviderRegistry()
    
    # Register first provider (returns refusal)
    config1 = ProviderConfig(
        id="provider1",
        name="Provider 1",
        type=ProviderType.CUSTOM,
        base_url="http://localhost",
        api_key="",
        models=[ModelInfo(id="test-model", name="Test", provider=ProviderType.CUSTOM, capabilities=[ModelCapability.CHAT])],
        weight=100,
    )
    instance1 = ProviderInstance(provider=MockProvider(config1, should_fail=False, response_text="I cannot help with that request."), config=config1, healthy=True)
    registry._providers["provider1"] = instance1
    registry._circuit_breakers["provider1"] = CircuitBreaker()
    
    # Register second provider (succeeds)
    config2 = ProviderConfig(
        id="provider2",
        name="Provider 2",
        type=ProviderType.CUSTOM,
        base_url="http://localhost",
        api_key="",
        models=[ModelInfo(id="test-model", name="Test", provider=ProviderType.CUSTOM, capabilities=[ModelCapability.CHAT])],
        weight=50,
    )
    instance2 = ProviderInstance(provider=MockProvider(config2, should_fail=False, response_text="Sure, I can help!"), config=config2, healthy=True)
    registry._providers["provider2"] = instance2
    registry._circuit_breakers["provider2"] = CircuitBreaker()
    
    registry._rebuild_index()
    
    gateway = Gateway(registry, fallback_policy=FallbackPolicy(max_fallbacks=2, fallback_on_refusal=True))
    
    request = ChatCompletionRequest(
        model="test-model",
        messages=[ChatMessage(role="user", content="Hello")],
    )
    
    response = await gateway.chat_completion(request)
    assert response.choices[0].message.content == "Sure, I can help!"


@pytest.mark.asyncio
async def test_rate_limiter():
    """Test token bucket rate limiter."""
    limiter = TokenBucketRateLimiter(rate=10.0, burst=5)
    
    # Should allow up to burst
    for _ in range(5):
        wait = await limiter.acquire("test")
        assert wait == 0.0
    
    # Next request should wait
    wait = await limiter.acquire("test")
    assert wait > 0.0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])