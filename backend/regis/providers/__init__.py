"""Provider abstraction and routing (doc 27, doc 28).

Defines the provider interface, built-in providers (9router, OpenAI-compatible),
routing strategies, retry/fallback logic, and usage tracking.
"""

from __future__ import annotations

import abc
import asyncio
import time
from dataclasses import dataclass, field
from enum import Enum, StrEnum
from typing import TYPE_CHECKING, Any, Optional, Protocol
from uuid import UUID

import httpx
from pydantic import BaseModel, Field

from regis.core.config import get_settings
from regis.core.ids import new_id

if TYPE_CHECKING:
    from collections.abc import AsyncIterator


class ProviderType(StrEnum):
    """Supported provider types."""

    NINEROUTER = "9router"
    OPENAI_COMPATIBLE = "openai_compatible"
    ANTHROPIC = "anthropic"
    OPENAI = "openai"
    GEMINI = "gemini"
    CUSTOM = "custom"


class ModelCapability(StrEnum):
    """Model capabilities for routing."""

    CHAT = "chat"
    COMPLETION = "completion"
    EMBEDDING = "embedding"
    IMAGE = "image"
    AUDIO = "audio"


@dataclass(frozen=True, slots=True)
class ModelInfo:
    """Model metadata from provider."""

    id: str
    name: str
    provider: ProviderType
    capabilities: list[ModelCapability] = field(default_factory=list)
    context_window: int = 4096
    max_output_tokens: int = 2048
    pricing: dict[str, float] = field(default_factory=dict)  # per 1M tokens
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ProviderConfig:
    """Configuration for a provider instance."""

    id: str
    name: str
    type: ProviderType
    base_url: str
    api_key: str
    models: list[ModelInfo] = field(default_factory=list)
    timeout: float = 60.0
    max_retries: int = 3
    weight: int = 100  # for weighted round-robin
    enabled: bool = True
    headers: dict[str, str] = field(default_factory=dict)
    extra: dict[str, Any] = field(default_factory=dict)


class ChatMessage(BaseModel):
    """Standardized chat message."""

    role: str = Field(pattern="^(system|user|assistant|tool)$")
    content: str | list[dict[str, Any]] = ""
    name: str | None = None
    tool_calls: list[dict[str, Any]] | None = None
    tool_call_id: str | None = None


class ChatCompletionRequest(BaseModel):
    """Standardized chat completion request."""

    model: str
    messages: list[ChatMessage]
    temperature: float | None = Field(default=None, ge=0, le=2)
    top_p: float | None = Field(default=None, ge=0, le=1)
    max_tokens: int | None = Field(default=None, ge=1)
    stream: bool = False
    stop: list[str] | str | None = None
    presence_penalty: float | None = Field(default=None, ge=-2, le=2)
    frequency_penalty: float | None = Field(default=None, ge=-2, le=2)
    response_format: dict[str, Any] | None = None
    tools: list[dict[str, Any]] | None = None
    tool_choice: str | dict[str, Any] | None = None
    user: str | None = None
    extra: dict[str, Any] = Field(default_factory=dict)


class Choice(BaseModel):
    """Completion choice."""

    index: int
    message: ChatMessage
    finish_reason: str | None = None


class Usage(BaseModel):
    """Token usage."""

    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class ChatCompletionResponse(BaseModel):
    """Standardized chat completion response."""

    id: str
    object: str = "chat.completion"
    created: int
    model: str
    choices: list[Choice]
    usage: Usage
    system_fingerprint: str | None = None


class ChatCompletionChunk(BaseModel):
    """Streaming chunk."""

    id: str
    object: str = "chat.completion.chunk"
    created: int
    model: str
    choices: list[dict[str, Any]]
    usage: Usage | None = None


class ProviderError(Exception):
    """Base provider error."""

    def __init__(
        self,
        message: str,
        *,
        provider: str,
        status_code: int | None = None,
        retryable: bool = False,
        upstream_error: Exception | None = None,
    ):
        super().__init__(message)
        self.provider = provider
        self.status_code = status_code
        self.retryable = retryable
        self.upstream_error = upstream_error


class ProviderUnavailableError(ProviderError):
    """Provider is unavailable (circuit open, all retries exhausted)."""

    def __init__(self, provider: str, message: str = "Provider unavailable"):
        super().__init__(message, provider=provider, retryable=True)


class RateLimitError(ProviderError):
    """Rate limit exceeded."""

    def __init__(self, provider: str, retry_after: float | None = None):
        super().__init__(
            "Rate limit exceeded",
            provider=provider,
            status_code=429,
            retryable=True,
        )
        self.retry_after = retry_after


class AuthenticationError(ProviderError):
    """Invalid API key."""

    def __init__(self, provider: str):
        super().__init__(
            "Invalid authentication",
            provider=provider,
            status_code=401,
            retryable=False,
        )


class Provider(Protocol):
    """Provider interface for LLM inference."""

    @property
    def config(self) -> ProviderConfig:
        ...

    async def list_models(self) -> list[ModelInfo]:
        ...

    async def chat_completion(
        self,
        request: ChatCompletionRequest,
    ) -> ChatCompletionResponse:
        ...

    async def chat_completion_stream(
        self,
        request: ChatCompletionRequest,
    ) -> AsyncIterator[ChatCompletionChunk]:
        ...

    async def health_check(self) -> bool:
        ...

    async def close(self) -> None:
        ...


class BaseProvider:
    """Base implementation with common HTTP logic."""

    def __init__(self, config: ProviderConfig):
        self._config = config
        self._client: httpx.AsyncClient | None = None

    @property
    def config(self) -> ProviderConfig:
        return self._config

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            headers = {
                "Content-Type": "application/json",
                **self._config.headers,
            }
            if self._config.api_key:
                headers["Authorization"] = f"Bearer {self._config.api_key}"
            self._client = httpx.AsyncClient(
                base_url=self._config.base_url,
                timeout=httpx.Timeout(self._config.timeout),
                headers=headers,
            )
        return self._client

    async def close(self) -> None:
        if self._client and not self._client.is_closed:
            await self._client.aclose()

    def _handle_error(self, response: httpx.Response) -> ProviderError:
        status = response.status_code
        try:
            data = response.json()
            message = data.get("error", {}).get("message", response.text)
        except Exception:
            message = response.text

        if status == 401:
            return AuthenticationError(self._config.id)
        if status == 429:
            retry_after = response.headers.get("Retry-After")
            return RateLimitError(self._config.id, float(retry_after) if retry_after else None)
        if status >= 500:
            return ProviderError(
                f"Provider error: {message}",
                provider=self._config.id,
                status_code=status,
                retryable=True,
            )
        return ProviderError(
            f"Request failed: {message}",
            provider=self._config.id,
            status_code=status,
            retryable=False,
        )

    async def health_check(self) -> bool:
        try:
            client = await self._get_client()
            response = await client.get("/health", timeout=5.0)
            return response.status_code == 200
        except Exception:
            return False

# Re-export gateway components
from regis.providers.gateway import (
    Gateway,
    RefusalDetector,
    RefusalPattern,
    RefusalResult,
    FallbackPolicy,
    TokenBucketRateLimiter,
    get_gateway,
)