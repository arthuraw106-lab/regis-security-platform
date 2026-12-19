"""Gemini provider adapter.

Supports Google Gemini API (Google AI Studio / Vertex AI).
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


class GeminiAdapter(ProviderAdapter):
    """Adapter for Google Gemini API."""

    def __init__(self, base_url: str | None = None, timeout: float = 60.0) -> None:
        self._default_base_url = base_url or os.getenv("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com")
        self._timeout = timeout

    @property
    def kind(self) -> ProviderKind:
        return ProviderKind.GEMINI

    @property
    def supported_capabilities(self) -> list[ModelCapability]:
        return [
            ModelCapability.CHAT,
            ModelCapability.COMPLETION,
            ModelCapability.EMBEDDING,
            ModelCapability.IMAGE_ANALYSIS,
            ModelCapability.VISION,
            ModelCapability.FUNCTION_CALLING,
            ModelCapability.STRUCTURED_OUTPUT,
        ]

    def _get_base_url(self, config: dict[str, Any]) -> str:
        """Get base URL from config or default."""
        return config.get("base_url", self._default_base_url)

    def _get_api_key(self, credentials: dict[str, Any], config: dict[str, Any]) -> str:
        """Get API key from credentials or config."""
        api_key = credentials.get("api_key") or config.get("api_key")
        if not api_key:
            raise ValueError("API key required for Gemini provider")
        return api_key

    def normalize_request(self, request: NormalizedRequest) -> dict[str, Any]:
        """Convert normalized request to Gemini format."""
        # Separate system instruction
        system_instruction = None
        contents = []

        for msg in request.messages:
            if msg.role == "system":
                system_instruction = {"parts": [{"text": msg.content or ""}]}
            else:
                role = "user" if msg.role == "user" else "model"
                parts = []

                if msg.content is not None:
                    # Handle vision content
                    if msg.images:
                        for img in msg.images:
                            if img.get("type") == "image_url":
                                parts.append({
                                    "file_data": {
                                        "file_uri": img["image_url"]["url"],
                                    },
                                })
                            elif img.get("type") == "base64":
                                parts.append({
                                    "inline_data": {
                                        "mime_type": img.get("mime_type", "image/png"),
                                        "data": img["data"],
                                    },
                                })
                        if msg.content:
                            parts.append({"text": msg.content})
                    else:
                        parts.append({"text": msg.content})

                if msg.tool_calls:
                    for tc in msg.tool_calls:
                        parts.append({
                            "function_call": {
                                "name": tc["function"]["name"],
                                "args": json.loads(tc["function"]["arguments"]),
                            },
                        })

                if parts:
                    contents.append({"role": role, "parts": parts})

        body: dict[str, Any] = {
            "contents": contents,
        }

        if system_instruction:
            body["system_instruction"] = system_instruction

        # Generation config
        generation_config: dict[str, Any] = {}
        if request.temperature is not None:
            generation_config["temperature"] = request.temperature
        if request.top_p is not None:
            generation_config["topP"] = request.top_p
        if request.max_tokens is not None:
            generation_config["maxOutputTokens"] = request.max_tokens
        if request.stop:
            generation_config["stopSequences"] = request.stop
        if request.response_format:
            # Handle JSON mode
            if request.response_format.get("type") == "json_object":
                generation_config["responseMimeType"] = "application/json"
        if generation_config:
            body["generationConfig"] = generation_config

        # Tools
        if request.tools:
            body["tools"] = self._convert_tools(request.tools)
            if request.tool_choice:
                body["toolConfig"] = self._convert_tool_choice(request.tool_choice)

        # Provider-specific extensions
        body.update(request.extra)

        return body

    def _convert_tools(self, tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Convert OpenAI tool format to Gemini format."""
        gemini_tools = []
        for tool in tools:
            if tool.get("type") == "function":
                fn = tool["function"]
                gemini_tools.append({
                    "functionDeclarations": [{
                        "name": fn["name"],
                        "description": fn.get("description", ""),
                        "parameters": fn.get("parameters", {"type": "object", "properties": {}}),
                    }],
                })
        return gemini_tools

    def _convert_tool_choice(self, tool_choice: str | dict[str, Any]) -> dict[str, Any]:
        """Convert OpenAI tool_choice to Gemini format."""
        if isinstance(tool_choice, str):
            if tool_choice == "auto":
                return {"functionCallingConfig": {"mode": "AUTO"}}
            elif tool_choice == "none":
                return {"functionCallingConfig": {"mode": "NONE"}}
            else:
                return {"functionCallingConfig": {"mode": "ANY"}}
        elif isinstance(tool_choice, dict):
            if tool_choice.get("type") == "function":
                return {
                    "functionCallingConfig": {
                        "mode": "ANY",
                        "allowedFunctionNames": [tool_choice["function"]["name"]],
                    }
                }
        return {"functionCallingConfig": {"mode": "AUTO"}}

    def normalize_response(self, response: dict[str, Any], model: str) -> NormalizedResponse:
        """Convert Gemini response to normalized format."""
        refusal = self.detect_refusal(response)

        choices: list[dict[str, Any]] = []
        candidates = response.get("candidates", [])
        for i, candidate in enumerate(candidates):
            content = candidate.get("content", {})
            parts = content.get("parts", [])

            message_content = ""
            tool_calls: list[dict[str, Any]] = []

            for part in parts:
                if "text" in part:
                    message_content += part["text"]
                elif "functionCall" in part:
                    fc = part["functionCall"]
                    tool_calls.append({
                        "id": f"call_{os.urandom(8).hex()}",
                        "type": "function",
                        "function": {
                            "name": fc.get("name", ""),
                            "arguments": json.dumps(fc.get("args", {})),
                        },
                    })

            message: dict[str, Any] = {"role": "assistant"}
            if message_content:
                message["content"] = message_content
            if tool_calls:
                message["tool_calls"] = tool_calls

            finish_reason = candidate.get("finishReason")
            # Map Gemini finish reasons
            finish_reason_map = {
                "STOP": "stop",
                "MAX_TOKENS": "length",
                "SAFETY": "content_filter",
                "RECITATION": "content_filter",
                "OTHER": "stop",
            }

            choices.append({
                "index": i,
                "message": message,
                "finish_reason": finish_reason_map.get(finish_reason, "stop"),
            })

        usage = response.get("usageMetadata")
        if usage:
            usage = {
                "prompt_tokens": usage.get("promptTokenCount", 0),
                "completion_tokens": usage.get("candidatesTokenCount", 0),
                "total_tokens": usage.get("totalTokenCount", 0),
            }

        return NormalizedResponse(
            id=response.get("id", f"gemini-{os.urandom(8).hex()}"),
            model=model,
            created=int(__import__("time").time()),
            choices=choices,
            usage=usage,
            refusal=refusal,
            raw_provider_response=response,
        )

    def detect_refusal(self, response: dict[str, Any]) -> RefusalInfo | None:
        """Detect refusal in Gemini response."""
        # Check candidates for safety ratings
        candidates = response.get("candidates", [])
        for candidate in candidates:
            finish_reason = candidate.get("finishReason")
            if finish_reason == "SAFETY":
                # Check safety ratings
                safety_ratings = candidate.get("safetyRatings", [])
                for rating in safety_ratings:
                    if rating.get("probability") in ("HIGH", "MEDIUM"):
                        category = rating.get("category", "UNKNOWN")
                        return RefusalInfo(
                            reason=RefusalReason.CONTENT_POLICY,
                            message=f"Content blocked: {category}",
                            provider_refusal_type="gemini_safety",
                            details={"category": category, "probability": rating.get("probability")},
                        )
                return RefusalInfo(
                    reason=RefusalReason.CONTENT_POLICY,
                    message="Content blocked by safety filters",
                    provider_refusal_type="gemini_safety",
                )

            if finish_reason == "RECITATION":
                return RefusalInfo(
                    reason=RefusalReason.COPYRIGHT,
                    message="Content blocked due to recitation",
                    provider_refusal_type="gemini_recitation",
                )

        # Check for error response
        if "error" in response:
            error = response["error"]
            error_code = error.get("code", 0)
            message = error.get("message", "")

            if error_code == 429:
                return RefusalInfo(
                    reason=RefusalReason.RATE_LIMITED,
                    message=message,
                    provider_refusal_type="rate_limit",
                )
            if error_code in (500, 503):
                return RefusalInfo(
                    reason=RefusalReason.MODEL_OVERLOADED,
                    message=message,
                    provider_refusal_type="overloaded",
                )
            if "quota" in message.lower():
                return RefusalInfo(
                    reason=RefusalReason.RATE_LIMITED,
                    message=message,
                    provider_refusal_type="quota_exceeded",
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
        api_key = self._get_api_key(credentials, config)
        body = self.normalize_request(request)

        # Determine model endpoint
        model_name = request.model
        if not model_name.startswith("models/"):
            model_name = f"models/{model_name}"

        url = f"{base_url}/v1beta/{model_name}:generateContent"
        params = {"key": api_key}

        headers = {
            "Content-Type": "application/json",
            **config.get("default_headers", {}),
        }

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.post(url, headers=headers, params=params, json=body)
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
        api_key = self._get_api_key(credentials, config)
        body = self.normalize_request(request)

        model_name = request.model
        if not model_name.startswith("models/"):
            model_name = f"models/{model_name}"

        url = f"{base_url}/v1beta/{model_name}:streamGenerateContent"
        params = {"key": api_key, "alt": "sse"}

        headers = {
            "Content-Type": "application/json",
            **config.get("default_headers", {}),
        }

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            async with client.stream("POST", url, headers=headers, params=params, json=body) as resp:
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
        choices = []

        candidates = chunk.get("candidates", [])
        for candidate in candidates:
            content = candidate.get("content", {})
            parts = content.get("parts", [])

            for part in parts:
                if "text" in part:
                    choices.append({
                        "index": candidate.get("index", 0),
                        "delta": {
                            "role": "assistant",
                            "content": part["text"],
                        },
                    })
                elif "functionCall" in part:
                    fc = part["functionCall"]
                    choices.append({
                        "index": candidate.get("index", 0),
                        "delta": {
                            "role": "assistant",
                            "tool_calls": [{
                                "id": f"call_{os.urandom(8).hex()}",
                                "type": "function",
                                "function": {
                                    "name": fc.get("name", ""),
                                    "arguments": json.dumps(fc.get("args", {})),
                                },
                            }],
                        },
                    })

            # Check for refusal
            finish_reason = candidate.get("finishReason")
            if finish_reason == "SAFETY":
                refusal = RefusalInfo(
                    reason=RefusalReason.CONTENT_POLICY,
                    message="Content blocked by safety filters",
                    provider_refusal_type="gemini_safety",
                )
            elif finish_reason == "RECITATION":
                refusal = RefusalInfo(
                    reason=RefusalReason.COPYRIGHT,
                    message="Content blocked due to recitation",
                    provider_refusal_type="gemini_recitation",
                )

        usage = None
        if "usageMetadata" in chunk:
            usage = chunk["usageMetadata"]
            usage = {
                "prompt_tokens": usage.get("promptTokenCount", 0),
                "completion_tokens": usage.get("candidatesTokenCount", 0),
                "total_tokens": usage.get("totalTokenCount", 0),
            }

        return StreamChunk(
            id=chunk.get("id", f"gemini-{os.urandom(8).hex()}"),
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
        """Generate embeddings."""
        base_url = self._get_base_url(config)
        api_key = self._get_api_key(credentials, config)

        model_name = model
        if not model_name.startswith("models/"):
            model_name = f"models/{model_name}"

        url = f"{base_url}/v1beta/{model_name}:embedContent"
        params = {"key": api_key}

        headers = {
            "Content-Type": "application/json",
            **config.get("default_headers", {}),
        }

        # Gemini embedContent processes one text at a time
        embeddings = []
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            for text in texts:
                body = {
                    "content": {"parts": [{"text": text}]},
                }
                resp = await client.post(url, headers=headers, params=params, json=body)
                resp.raise_for_status()
                data = resp.json()
                embeddings.append(data.get("embedding", {}).get("values", []))

        return embeddings

    async def health_check(
        self,
        credentials: dict[str, Any],
        config: dict[str, Any],
    ) -> bool:
        """Check provider health."""
        base_url = self._get_base_url(config)
        api_key = self._get_api_key(credentials, config)

        url = f"{base_url}/v1beta/models"
        params = {"key": api_key}

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(url, params=params)
                return resp.status_code == 200
        except Exception:
            return False