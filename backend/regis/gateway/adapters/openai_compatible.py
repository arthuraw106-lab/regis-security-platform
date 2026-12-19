"""OpenAI-compatible provider adapter.

Supports OpenAI API and compatible providers (Azure OpenAI, local models via vLLM, etc.).
"""

from __future__ import annotations

import json
import os
from typing import Any, AsyncGenerator

import httpx

from regis.gateway.core import (
    ModelCapability,
    NormalizedMessage,
    NormalizedRequest,
    NormalizedResponse,
    ProviderAdapter,
    ProviderKind,
    RefusalInfo,
    RefusalReason,
    StreamChunk,
)


class OpenAICompatibleAdapter(ProviderAdapter):
    """Adapter for OpenAI-compatible APIs."""

    def __init__(self, base_url: str | None = None, timeout: float = 60.0) -> None:
        self._default_base_url = base_url or os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
        self._timeout = timeout

    @property
    def kind(self) -> ProviderKind:
        return ProviderKind.OPENAI_COMPATIBLE

    @property
    def supported_capabilities(self) -> list[ModelCapability]:
        return [
            ModelCapability.CHAT,
            ModelCapability.COMPLETION,
            ModelCapability.EMBEDDING,
            ModelCapability.IMAGE_GENERATION,
            ModelCapability.IMAGE_ANALYSIS,
            ModelCapability.AUDIO_TRANSCRIPTION,
            ModelCapability.MODERATION,
            ModelCapability.FUNCTION_CALLING,
            ModelCapability.STRUCTURED_OUTPUT,
            ModelCapability.VISION,
        ]

    def _get_headers(self, credentials: dict[str, Any], config: dict[str, Any]) -> dict[str, str]:
        """Build request headers."""
        api_key = credentials.get("api_key") or config.get("api_key")
        if not api_key:
            raise ValueError("API key required for OpenAI-compatible provider")

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

        # Add custom headers from config
        extra_headers = config.get("default_headers", {})
        headers.update(extra_headers)

        # Azure OpenAI specific
        if config.get("azure_deployment"):
            headers["api-key"] = api_key  # Azure uses api-key header

        return headers

    def _get_base_url(self, config: dict[str, Any]) -> str:
        """Get base URL from config or default."""
        return config.get("base_url", self._default_base_url)

    def normalize_request(self, request: NormalizedRequest) -> dict[str, Any]:
        """Convert normalized request to OpenAI format."""
        messages: list[dict[str, Any]] = []
        for msg in request.messages:
            openai_msg: dict[str, Any] = {"role": msg.role}
            if msg.content is not None:
                openai_msg["content"] = msg.content
            if msg.name:
                openai_msg["name"] = msg.name
            if msg.tool_call_id:
                openai_msg["tool_call_id"] = msg.tool_call_id
            if msg.tool_calls:
                openai_msg["tool_calls"] = msg.tool_calls
            if msg.images:
                # Convert to OpenAI vision format
                content: list[dict[str, Any]] = []
                if msg.content:
                    content.append({"type": "text", "text": msg.content})
                for img in msg.images:
                    if img.get("type") == "image_url":
                        content.append({"type": "image_url", "image_url": img["image_url"]})
                    elif img.get("type") == "base64":
                        content.append({
                            "type": "image_url",
                            "image_url": {"url": f"data:{img.get('mime_type', 'image/png')};base64,{img['data']}"}
                        })
                openai_msg["content"] = content
            messages.append(openai_msg)

        body = {
            "model": request.model,
            "messages": messages,
            "stream": request.stream,
        }

        # Optional parameters
        if request.temperature is not None:
            body["temperature"] = request.temperature
        if request.top_p is not None:
            body["top_p"] = request.top_p
        if request.max_tokens is not None:
            body["max_tokens"] = request.max_tokens
        if request.tools:
            body["tools"] = request.tools
            if request.tool_choice:
                body["tool_choice"] = request.tool_choice
        if request.response_format:
            body["response_format"] = request.response_format
        if request.seed is not None:
            body["seed"] = request.seed
        if request.stop:
            body["stop"] = request.stop
        if request.presence_penalty is not None:
            body["presence_penalty"] = request.presence_penalty
        if request.frequency_penalty is not None:
            body["frequency_penalty"] = request.frequency_penalty
        if request.logit_bias:
            body["logit_bias"] = request.logit_bias
        if request.user:
            body["user"] = request.user

        # Provider-specific extensions
        body.update(request.extra)

        return body

    def normalize_response(self, response: dict[str, Any], model: str) -> NormalizedResponse:
        """Convert OpenAI response to normalized format."""
        # Check for refusal
        refusal = self.detect_refusal(response)

        choices = []
        for choice in response.get("choices", []):
            norm_choice = {
                "index": choice.get("index", 0),
                "finish_reason": choice.get("finish_reason"),
            }
            if "message" in choice:
                msg = choice["message"]
                norm_choice["message"] = {
                    "role": msg.get("role", "assistant"),
                    "content": msg.get("content"),
                    "tool_calls": msg.get("tool_calls"),
                    "refusal": msg.get("refusal"),  # OpenAI sometimes includes refusal in message
                }
            elif "text" in choice:
                norm_choice["text"] = choice["text"]
            choices.append(norm_choice)

        usage = response.get("usage")
        if usage:
            usage = {
                "prompt_tokens": usage.get("prompt_tokens", 0),
                "completion_tokens": usage.get("completion_tokens", 0),
                "total_tokens": usage.get("total_tokens", 0),
            }

        return NormalizedResponse(
            id=response.get("id", f"chatcmpl-{os.urandom(8).hex()}"),
            model=response.get("model", model),
            created=response.get("created", int(__import__("time").time())),
            choices=choices,
            usage=usage,
            refusal=refusal,
            raw_provider_response=response,
        )

    def detect_refusal(self, response: dict[str, Any]) -> RefusalInfo | None:
        """Detect refusal in OpenAI response."""
        # Check choices for refusal
        for choice in response.get("choices", []):
            # OpenAI-style refusal in message
            msg = choice.get("message", {})
            if msg.get("refusal"):
                return RefusalInfo(
                    reason=RefusalReason.CONTENT_POLICY,
                    message=msg["refusal"],
                    provider_refusal_type="openai_refusal",
                )

            # Check finish_reason
            finish_reason = choice.get("finish_reason")
            if finish_reason == "content_filter":
                return RefusalInfo(
                    reason=RefusalReason.CONTENT_POLICY,
                    message="Content filtered by provider",
                    provider_refusal_type="content_filter",
                )

            # Check for refusal in delta (streaming)
            delta = choice.get("delta", {})
            if delta.get("refusal"):
                return RefusalInfo(
                    reason=RefusalReason.CONTENT_POLICY,
                    message=delta["refusal"],
                    provider_refusal_type="openai_refusal",
                )

        # Check for error response
        if "error" in response:
            error = response["error"]
            error_type = error.get("type", "")
            error_code = error.get("code", "")
            message = error.get("message", "")

            if "content_policy" in error_code or "content_policy" in error_type:
                return RefusalInfo(
                    reason=RefusalReason.CONTENT_POLICY,
                    message=message,
                    provider_refusal_type="openai_error",
                )
            if "rate_limit" in error_code or "429" in str(error.get("status", "")):
                return RefusalInfo(
                    reason=RefusalReason.RATE_LIMITED,
                    message=message,
                    provider_refusal_type="rate_limit",
                )
            if "context_length" in error_code or "max_tokens" in error_code:
                return RefusalInfo(
                    reason=RefusalReason.CONTEXT_LENGTH,
                    message=message,
                    provider_refusal_type="context_length",
                )

        return None

    async def chat(
        self,
        request: NormalizedRequest,
        credentials: dict[str, Any],
        config: dict[str, Any],
    ) -> NormalizedResponse:
        """Execute chat completion."""
        base_url = self._get_base_url(config)
        headers = self._get_headers(credentials, config)
        body = self.normalize_request(request)

        # Determine endpoint
        if config.get("azure_deployment"):
            # Azure OpenAI format
            api_version = config.get("api_version", "2024-02-15-preview")
            deployment = config["azure_deployment"]
            url = f"{base_url}/openai/deployments/{deployment}/chat/completions?api-version={api_version}"
        else:
            url = f"{base_url}/chat/completions"

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.post(url, headers=headers, json=body)
            resp.raise_for_status()
            data = resp.json()

        return self.normalize_response(data, request.model)

    async def stream_chat(
        self,
        request: NormalizedRequest,
        credentials: dict[str, Any],
        config: dict[str, Any],
    ) -> AsyncGenerator[StreamChunk, None]:
        """Execute streaming chat completion."""
        base_url = self._get_base_url(config)
        headers = self._get_headers(credentials, config)
        body = self.normalize_request(request)
        body["stream"] = True
        body["stream_options"] = {"include_usage": True}

        if config.get("azure_deployment"):
            api_version = config.get("api_version", "2024-02-15-preview")
            deployment = config["azure_deployment"]
            url = f"{base_url}/openai/deployments/{deployment}/chat/completions?api-version={api_version}"
        else:
            url = f"{base_url}/chat/completions"

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            async with client.stream("POST", url, headers=headers, json=body) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    line = line.strip()
                    if not line or line == "data: [DONE]":
                        continue
                    if line.startswith("data: "):
                        line = line[6:]
                    try:
                        chunk = json.loads(line)
                        yield self._normalize_stream_chunk(chunk, request.model)
                    except json.JSONDecodeError:
                        continue

    def _normalize_stream_chunk(self, chunk: dict[str, Any], model: str) -> StreamChunk:
        """Normalize streaming chunk."""
        refusal = None
        for choice in chunk.get("choices", []):
            delta = choice.get("delta", {})
            if delta.get("refusal"):
                refusal = RefusalInfo(
                    reason=RefusalReason.CONTENT_POLICY,
                    message=delta["refusal"],
                    provider_refusal_type="openai_refusal",
                )
            if choice.get("finish_reason") == "content_filter":
                refusal = RefusalInfo(
                    reason=RefusalReason.CONTENT_POLICY,
                    message="Content filtered by provider",
                    provider_refusal_type="content_filter",
                )

        usage = chunk.get("usage")
        if usage:
            usage = {
                "prompt_tokens": usage.get("prompt_tokens", 0),
                "completion_tokens": usage.get("completion_tokens", 0),
                "total_tokens": usage.get("total_tokens", 0),
            }

        return StreamChunk(
            id=chunk.get("id", f"chatcmpl-{os.urandom(8).hex()}"),
            model=chunk.get("model", model),
            created=chunk.get("created", int(__import__("time").time())),
            choices=chunk.get("choices", []),
            usage=usage,
            refusal=refusal,
        )

    async def embedding(
        self,
        texts: list[str],
        model: str,
        credentials: dict[str, Any],
        config: dict[str, Any],
    ) -> list[list[float]]:
        """Generate embeddings."""
        base_url = self._get_base_url(config)
        headers = self._get_headers(credentials, config)

        if config.get("azure_deployment"):
            api_version = config.get("api_version", "2024-02-15-preview")
            deployment = config["azure_deployment"]
            url = f"{base_url}/openai/deployments/{deployment}/embeddings?api-version={api_version}"
        else:
            url = f"{base_url}/embeddings"

        body = {"model": model, "input": texts}

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.post(url, headers=headers, json=body)
            resp.raise_for_status()
            data = resp.json()

        return [item["embedding"] for item in data.get("data", [])]

    async def health_check(
        self,
        credentials: dict[str, Any],
        config: dict[str, Any],
    ) -> bool:
        """Check provider health."""
        base_url = self._get_base_url(config)
        headers = self._get_headers(credentials, config)

        if config.get("azure_deployment"):
            api_version = config.get("api_version", "2024-02-15-preview")
            deployment = config["azure_deployment"]
            url = f"{base_url}/openai/deployments/{deployment}/models?api-version={api_version}"
        else:
            url = f"{base_url}/models"

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(url, headers=headers)
                return resp.status_code == 200
        except Exception:
            return False