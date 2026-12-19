"""Anthropic provider adapter.

Supports Anthropic Claude API.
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


class AnthropicAdapter(ProviderAdapter):
    """Adapter for Anthropic Claude API."""

    def __init__(self, base_url: str | None = None, timeout: float = 60.0) -> None:
        self._default_base_url = base_url or os.getenv("ANTHROPIC_BASE_URL", "https://api.anthropic.com")
        self._timeout = timeout

    @property
    def kind(self) -> ProviderKind:
        return ProviderKind.ANTHROPIC

    @property
    def supported_capabilities(self) -> list[ModelCapability]:
        return [
            ModelCapability.CHAT,
            ModelCapability.COMPLETION,
            ModelCapability.IMAGE_ANALYSIS,
            ModelCapability.VISION,
            ModelCapability.FUNCTION_CALLING,
            ModelCapability.STRUCTURED_OUTPUT,
        ]

    def _get_headers(self, credentials: dict[str, Any], config: dict[str, Any]) -> dict[str, str]:
        """Build request headers."""
        api_key = credentials.get("api_key") or config.get("api_key")
        if not api_key:
            raise ValueError("API key required for Anthropic provider")

        return {
            "x-api-key": api_key,
            "Content-Type": "application/json",
            "anthropic-version": "2023-06-01",
            **config.get("default_headers", {}),
        }

    def _get_base_url(self, config: dict[str, Any]) -> str:
        """Get base URL from config or default."""
        return config.get("base_url", self._default_base_url)

    def normalize_request(self, request: NormalizedRequest) -> dict[str, Any]:
        """Convert normalized request to Anthropic format."""
        # Separate system message
        system_messages: list[str] = []
        messages: list[dict[str, Any]] = []

        for msg in request.messages:
            if msg.role == "system":
                system_messages.append(msg.content or "")
            else:
                anth_msg: dict[str, Any] = {"role": msg.role}
                if msg.content is not None:
                    # Handle vision content
                    if msg.images:
                        content: list[dict[str, Any]] = []
                        if msg.content:
                            content.append({"type": "text", "text": msg.content})
                        for img in msg.images:
                            if img.get("type") == "image_url":
                                content.append({
                                    "type": "image",
                                    "source": {
                                        "type": "url",
                                        "url": img["image_url"]["url"],
                                    },
                                })
                            elif img.get("type") == "base64":
                                content.append({
                                    "type": "image",
                                    "source": {
                                        "type": "base64",
                                        "media_type": img.get("mime_type", "image/png"),
                                        "data": img["data"],
                                    },
                                })
                        anth_msg["content"] = content
                    else:
                        anth_msg["content"] = msg.content

                if msg.tool_calls:
                    # Convert OpenAI tool calls to Anthropic format
                    anth_msg["content"] = anth_msg.get("content", [])
                    if isinstance(anth_msg["content"], str):
                        anth_msg["content"] = [{"type": "text", "text": anth_msg["content"]}]
                    for tc in msg.tool_calls:
                        anth_msg["content"].append({
                            "type": "tool_use",
                            "id": tc["id"],
                            "name": tc["function"]["name"],
                            "input": json.loads(tc["function"]["arguments"]),
                        })

                messages.append(anth_msg)

        body: dict[str, Any] = {
            "model": request.model,
            "messages": messages,
            "stream": request.stream,
        }

        if system_messages:
            body["system"] = "\n".join(system_messages)

        # Optional parameters
        if request.temperature is not None:
            body["temperature"] = request.temperature
        if request.top_p is not None:
            body["top_p"] = request.top_p
        if request.max_tokens is not None:
            body["max_tokens"] = request.max_tokens
        if request.tools:
            body["tools"] = self._convert_tools(request.tools)
            if request.tool_choice:
                body["tool_choice"] = self._convert_tool_choice(request.tool_choice)
        if request.stop:
            body["stop_sequences"] = request.stop

        # Provider-specific extensions
        body.update(request.extra)

        return body

    def _convert_tools(self, tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Convert OpenAI tool format to Anthropic format."""
        anth_tools = []
        for tool in tools:
            if tool.get("type") == "function":
                fn = tool["function"]
                anth_tools.append({
                    "name": fn["name"],
                    "description": fn.get("description", ""),
                    "input_schema": fn.get("parameters", {"type": "object", "properties": {}}),
                })
        return anth_tools

    def _convert_tool_choice(self, tool_choice: str | dict[str, Any]) -> dict[str, Any]:
        """Convert OpenAI tool_choice to Anthropic format."""
        if isinstance(tool_choice, str):
            if tool_choice == "auto":
                return {"type": "auto"}
            elif tool_choice == "none":
                return {"type": "none"}
            else:
                return {"type": "any"}
        elif isinstance(tool_choice, dict):
            if tool_choice.get("type") == "function":
                return {
                    "type": "tool",
                    "name": tool_choice["function"]["name"],
                }
        return {"type": "auto"}

    def normalize_response(self, response: dict[str, Any], model: str) -> NormalizedResponse:
        """Convert Anthropic response to normalized format."""
        refusal = self.detect_refusal(response)

        choices = []
        content = response.get("content", [])
        for i, block in enumerate(content):
            if block.get("type") == "text":
                choices.append({
                    "index": i,
                    "message": {
                        "role": "assistant",
                        "content": block.get("text"),
                    },
                    "finish_reason": response.get("stop_reason"),
                })
            elif block.get("type") == "tool_use":
                choices.append({
                    "index": i,
                    "message": {
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [{
                            "id": block.get("id"),
                            "type": "function",
                            "function": {
                                "name": block.get("name"),
                                "arguments": json.dumps(block.get("input", {})),
                            },
                        }],
                    },
                    "finish_reason": "tool_calls",
                })

        usage = response.get("usage")
        if usage:
            usage = {
                "prompt_tokens": usage.get("input_tokens", 0),
                "completion_tokens": usage.get("output_tokens", 0),
                "total_tokens": usage.get("input_tokens", 0) + usage.get("output_tokens", 0),
            }

        return NormalizedResponse(
            id=response.get("id", f"msg_{os.urandom(8).hex()}"),
            model=response.get("model", model),
            created=int(__import__("time").time()),
            choices=choices,
            usage=usage,
            refusal=refusal,
            raw_provider_response=response,
        )

    def detect_refusal(self, response: dict[str, Any]) -> RefusalInfo | None:
        """Detect refusal in Anthropic response."""
        # Check stop_reason for refusal
        stop_reason = response.get("stop_reason")
        if stop_reason == "refusal":
            # Look for refusal content
            for block in response.get("content", []):
                if block.get("type") == "text" and "refusal" in block.get("text", "").lower():
                    return RefusalInfo(
                        reason=RefusalReason.CONTENT_POLICY,
                        message=block.get("text", "Content refused"),
                        provider_refusal_type="anthropic_refusal",
                    )
            return RefusalInfo(
                reason=RefusalReason.CONTENT_POLICY,
                message="Content refused by model",
                provider_refusal_type="anthropic_refusal",
            )

        # Check for content filter
        if stop_reason == "content_filter":
            return RefusalInfo(
                reason=RefusalReason.CONTENT_POLICY,
                message="Content filtered by provider",
                provider_refusal_type="content_filter",
            )

        # Check for error response
        if "error" in response:
            error = response["error"]
            error_type = error.get("type", "")
            message = error.get("message", "")

            if "rate_limit" in error_type:
                return RefusalInfo(
                    reason=RefusalReason.RATE_LIMITED,
                    message=message,
                    provider_refusal_type="rate_limit",
                )
            if "overloaded" in error_type or "capacity" in error_type:
                return RefusalInfo(
                    reason=RefusalReason.MODEL_OVERLOADED,
                    message=message,
                    provider_refusal_type="overloaded",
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

        url = f"{base_url}/v1/messages"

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

        url = f"{base_url}/v1/messages"

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            async with client.stream("POST", url, headers=headers, json=body) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    line = line.strip()
                    if not line:
                        continue
                    if line.startswith("event: "):
                        continue  # Skip event lines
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
        choices = []

        event_type = chunk.get("type")
        if event_type == "content_block_delta":
            delta = chunk.get("delta", {})
            if delta.get("type") == "text_delta":
                choices.append({
                    "index": chunk.get("index", 0),
                    "delta": {
                        "role": "assistant",
                        "content": delta.get("text"),
                    },
                })
            elif delta.get("type") == "input_json_delta":
                # Tool use streaming
                choices.append({
                    "index": chunk.get("index", 0),
                    "delta": {
                        "role": "assistant",
                        "tool_calls": [{
                            "id": chunk.get("id"),
                            "type": "function",
                            "function": {
                                "name": "",
                                "arguments": delta.get("partial_json", ""),
                            },
                        }],
                    },
                })

        # Check for refusal in stream
        if event_type == "message_stop":
            stop_reason = chunk.get("stop_reason")
            if stop_reason == "refusal":
                refusal = RefusalInfo(
                    reason=RefusalReason.CONTENT_POLICY,
                    message="Content refused by model",
                    provider_refusal_type="anthropic_refusal",
                )
            elif stop_reason == "content_filter":
                refusal = RefusalInfo(
                    reason=RefusalReason.CONTENT_POLICY,
                    message="Content filtered by provider",
                    provider_refusal_type="content_filter",
                )

        usage = None
        if event_type == "message_delta" and "usage" in chunk:
            usage = chunk["usage"]
            usage = {
                "prompt_tokens": usage.get("input_tokens", 0),
                "completion_tokens": usage.get("output_tokens", 0),
                "total_tokens": usage.get("input_tokens", 0) + usage.get("output_tokens", 0),
            }

        return StreamChunk(
            id=chunk.get("id", f"msg_{os.urandom(8).hex()}"),
            model=model,
            created=int(__import__("time").time()),
            choices=choices,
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
        """Generate embeddings (not supported by Anthropic yet)."""
        raise NotImplementedError("Anthropic does not currently support embeddings API")

    async def health_check(
        self,
        credentials: dict[str, Any],
        config: dict[str, Any],
    ) -> bool:
        """Check provider health."""
        base_url = self._get_base_url(config)
        headers = self._get_headers(credentials, config)

        url = f"{base_url}/v1/models"

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(url, headers=headers)
                return resp.status_code == 200
        except Exception:
            return False