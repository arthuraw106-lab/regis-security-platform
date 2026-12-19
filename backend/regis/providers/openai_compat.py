"""OpenAI-compatible provider (generic).

Works with any OpenAI-compatible API (vLLM, TGI, Ollama, LocalAI, etc.).
"""

from __future__ import annotations

import json
import time
from typing import TYPE_CHECKING, Any

import httpx

from regis.providers import (
    BaseProvider,
    ChatCompletionChunk,
    ChatCompletionRequest,
    ChatCompletionResponse,
    Choice,
    ModelCapability,
    ModelInfo,
    ProviderConfig,
    ProviderError,
    ProviderUnavailableError,
    Usage,
)

if TYPE_CHECKING:
    from collections.abc import AsyncIterator


class OpenAICompatibleProvider(BaseProvider):
    """Generic OpenAI-compatible provider."""

    def __init__(self, config: ProviderConfig):
        super().__init__(config)
        self._models_cache: list[ModelInfo] | None = None
        self._cache_time: float = 0
        self._cache_ttl = 300

    async def list_models(self) -> list[ModelInfo]:
        """Fetch models from /v1/models endpoint."""
        now = time.time()
        if self._models_cache and (now - self._cache_time) < self._cache_ttl:
            return self._models_cache

        client = await self._get_client()
        try:
            response = await client.get("/v1/models")
            response.raise_for_status()
            data = response.json()
        except httpx.HTTPError as e:
            if self._models_cache:
                return self._models_cache
            raise ProviderError(
                f"Failed to fetch models: {e}",
                provider=self.config.id,
                retryable=True,
                upstream_error=e,
            ) from e

        models = []
        for m in data.get("data", []):
            model_id = m.get("id", "")
            caps = [ModelCapability.CHAT]
            if "embedding" in model_id.lower():
                caps = [ModelCapability.EMBEDDING]

            models.append(
                ModelInfo(
                    id=model_id,
                    name=m.get("name", model_id),
                    provider=self.config.type,
                    capabilities=caps,
                    context_window=m.get("context_window", 4096),
                    max_output_tokens=m.get("max_output_tokens", 2048),
                    pricing={},
                    metadata=m,
                )
            )

        self._models_cache = models
        self._cache_time = now
        return models

    def _transform_request(self, request: ChatCompletionRequest) -> dict[str, Any]:
        data = {
            "model": request.model,
            "messages": [msg.model_dump(exclude_none=True) for msg in request.messages],
            "stream": request.stream,
        }

        optional_fields = [
            "temperature",
            "top_p",
            "max_tokens",
            "stop",
            "presence_penalty",
            "frequency_penalty",
            "response_format",
            "tools",
            "tool_choice",
            "user",
        ]
        for field in optional_fields:
            value = getattr(request, field)
            if value is not None:
                data[field] = value

        if request.extra:
            data.update(request.extra)

        return data

    def _transform_response(
        self, data: dict[str, Any], request_model: str
    ) -> ChatCompletionResponse:
        choices = []
        for i, choice in enumerate(data.get("choices", [])):
            msg_data = choice.get("message", {})
            tool_calls = msg_data.get("tool_calls")
            message = self._build_message(msg_data, tool_calls)
            choices.append(
                Choice(
                    index=i,
                    message=message,
                    finish_reason=choice.get("finish_reason"),
                )
            )

        usage_data = data.get("usage", {})
        usage = Usage(
            prompt_tokens=usage_data.get("prompt_tokens", 0),
            completion_tokens=usage_data.get("completion_tokens", 0),
            total_tokens=usage_data.get("total_tokens", 0),
        )

        return ChatCompletionResponse(
            id=data.get("id", f"cmpl-{int(time.time() * 1000)}"),
            created=data.get("created", int(time.time())),
            model=data.get("model", request_model),
            choices=choices,
            usage=usage,
            system_fingerprint=data.get("system_fingerprint"),
        )

    def _build_message(
        self, msg_data: dict[str, Any], tool_calls: list[dict[str, Any]] | None
    ) -> Any:
        from regis.providers import ChatMessage

        content = msg_data.get("content", "")
        if content is None:
            content = ""

        return ChatMessage(
            role=msg_data.get("role", "assistant"),
            content=content,
            name=msg_data.get("name"),
            tool_calls=tool_calls,
            tool_call_id=msg_data.get("tool_call_id"),
        )

    async def chat_completion(
        self,
        request: ChatCompletionRequest,
    ) -> ChatCompletionResponse:
        client = await self._get_client()
        payload = self._transform_request(request)

        last_error: ProviderError | None = None
        for attempt in range(self.config.max_retries + 1):
            try:
                response = await client.post("/v1/chat/completions", json=payload)
                if response.is_success:
                    return self._transform_response(response.json(), request.model)

                error = self._handle_error(response)
                last_error = error

                if not error.retryable or attempt == self.config.max_retries:
                    raise error

                await asyncio.sleep(2**attempt * 0.5)

            except httpx.TimeoutException as e:
                last_error = ProviderError(
                    "Request timeout",
                    provider=self.config.id,
                    retryable=True,
                    upstream_error=e,
                )
                if attempt == self.config.max_retries:
                    raise
                await asyncio.sleep(2**attempt * 0.5)

            except httpx.HTTPError as e:
                last_error = ProviderError(
                    f"Connection error: {e}",
                    provider=self.config.id,
                    retryable=True,
                    upstream_error=e,
                )
                if attempt == self.config.max_retries:
                    raise
                await asyncio.sleep(2**attempt * 0.5)

        raise ProviderUnavailableError(
            self.config.id,
            f"All retries exhausted: {last_error}",
        )

    async def chat_completion_stream(
        self,
        request: ChatCompletionRequest,
    ) -> AsyncIterator[ChatCompletionChunk]:
        client = await self._get_client()
        payload = self._transform_request(request)
        payload["stream"] = True
        payload["stream_options"] = {"include_usage": True}

        async with client.stream("POST", "/v1/chat/completions", json=payload) as response:
            if not response.is_success:
                error = self._handle_error(response)
                raise error

            async for line in response.aiter_lines():
                if not line or not line.startswith("data: "):
                    continue

                data_str = line[6:]
                if data_str == "[DONE]":
                    break

                try:
                    data = json.loads(data_str)
                    yield self._transform_chunk(data, request.model)
                except json.JSONDecodeError:
                    continue

    def _transform_chunk(
        self, data: dict[str, Any], request_model: str
    ) -> ChatCompletionChunk:
        choices = []
        for choice in data.get("choices", []):
            delta = choice.get("delta", {})
            choice_dict = {
                "index": choice.get("index", 0),
                "delta": {
                    "role": delta.get("role"),
                    "content": delta.get("content", ""),
                    "tool_calls": delta.get("tool_calls"),
                },
                "finish_reason": choice.get("finish_reason"),
            }
            choice_dict["delta"] = {k: v for k, v in choice_dict["delta"].items() if v is not None}
            choices.append(choice_dict)

        return ChatCompletionChunk(
            id=data.get("id", f"cmpl-{int(time.time() * 1000)}"),
            created=data.get("created", int(time.time())),
            model=data.get("model", request_model),
            choices=choices,
        )


# Need to import asyncio
import asyncio