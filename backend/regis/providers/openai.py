"""OpenAI native provider adapter."""

from __future__ import annotations

import json
import os
import time
from typing import Any, AsyncIterator

import httpx

from regis.providers import (
    ProviderConfig,
    ProviderType,
    ChatCompletionRequest,
    ChatCompletionResponse,
    ChatCompletionChunk,
    ModelCapability,
    ModelInfo,
    ChatMessage,
    Choice,
    Usage,
    BaseProvider,
)


class OpenAIAdapter(BaseProvider):
    """Native OpenAI API adapter."""

    def __init__(self, config: ProviderConfig, http_client: httpx.AsyncClient | None = None):
        super().__init__(config)
        self._http_client = http_client
        self._owns_client = http_client is None

    @property
    def provider_type(self) -> ProviderType:
        return ProviderType.OPENAI

    @property
    def base_url(self) -> str:
        return self.config.base_url or "https://api.openai.com"

    def _get_headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.config.api_key}",
            "Content-Type": "application/json",
        }

    def _convert_response(self, response: dict[str, Any], model: str) -> ChatCompletionResponse:
        """Convert OpenAI response to unified format."""
        choice = response.get("choices", [{}])[0]
        message_data = choice.get("message", {})
        
        message = ChatMessage(
            role=message_data.get("role", "assistant"),
            content=message_data.get("content"),
            tool_calls=message_data.get("tool_calls"),
        )
        
        return ChatCompletionResponse(
            id=response.get("id", f"chatcmpl_{os.urandom(8).hex()}"),
            created=response.get("created", int(time.time())),
            model=model,
            choices=[Choice(
                index=0,
                message=message,
                finish_reason=choice.get("finish_reason", "stop"),
            )],
            usage=Usage(
                prompt_tokens=response.get("usage", {}).get("prompt_tokens", 0),
                completion_tokens=response.get("usage", {}).get("completion_tokens", 0),
                total_tokens=response.get("usage", {}).get("total_tokens", 0),
            ),
        )

    def _convert_chunk(self, chunk_data: dict[str, Any], model: str) -> ChatCompletionChunk | None:
        """Convert OpenAI streaming chunk to unified format."""
        choices = chunk_data.get("choices", [])
        if not choices:
            return None
        
        choice = choices[0]
        delta = choice.get("delta", {})
        
        # Only yield if there's actual content
        if not delta and choice.get("finish_reason") is None:
            return None
        
        delta_dict = {}
        if delta.get("role"):
            delta_dict["role"] = delta.get("role")
        if delta.get("content") is not None:
            delta_dict["content"] = delta.get("content")
        if delta.get("tool_calls"):
            delta_dict["tool_calls"] = delta.get("tool_calls")
        
        return ChatCompletionChunk(
            id=chunk_data.get("id", ""),
            created=chunk_data.get("created", int(time.time())),
            model=model,
            choices=[{
                "index": 0,
                "delta": delta_dict,
                "finish_reason": choice.get("finish_reason"),
            }],
            usage=Usage(
                prompt_tokens=chunk_data.get("usage", {}).get("prompt_tokens", 0),
                completion_tokens=chunk_data.get("usage", {}).get("completion_tokens", 0),
                total_tokens=chunk_data.get("usage", {}).get("total_tokens", 0),
            ) if chunk_data.get("usage") else None,
        )

    async def _ensure_client(self) -> httpx.AsyncClient:
        if self._http_client is None:
            self._http_client = httpx.AsyncClient(
                timeout=httpx.Timeout(self.config.timeout or 60.0),
                limits=httpx.Limits(max_connections=20),
            )
        return self._http_client

    async def list_models(self) -> list[ModelInfo]:
        """List available models from OpenAI."""
        try:
            client = await self._ensure_client()
            response = await client.get(
                f"{self.base_url}/v1/models",
                headers=self._get_headers(),
            )
            response.raise_for_status()
            data = response.json()
            
            models = []
            for m in data.get("data", []):
                model_id = m.get("id", "")
                # Filter for chat models
                if any(x in model_id for x in ["gpt", "chat"]):
                    models.append(ModelInfo(
                        id=model_id,
                        name=model_id,
                        provider=ProviderType.OPENAI,
                        capabilities=[ModelCapability.CHAT],
                        context_window=128000 if "gpt-4" in model_id else 4096,
                        max_output_tokens=4096,
                        pricing={},  # Would need separate pricing API
                    ))
            return models
        except Exception:
            # Fallback static models
            return [
                ModelInfo(
                    id="gpt-4o",
                    name="GPT-4o",
                    provider=ProviderType.OPENAI,
                    capabilities=[ModelCapability.CHAT],
                    context_window=128000,
                    max_output_tokens=4096,
                    pricing={"input_per_1m": 2.5, "output_per_1m": 10.0},
                ),
                ModelInfo(
                    id="gpt-4o-mini",
                    name="GPT-4o Mini",
                    provider=ProviderType.OPENAI,
                    capabilities=[ModelCapability.CHAT],
                    context_window=128000,
                    max_output_tokens=4096,
                    pricing={"input_per_1m": 0.15, "output_per_1m": 0.6},
                ),
                ModelInfo(
                    id="gpt-4-turbo",
                    name="GPT-4 Turbo",
                    provider=ProviderType.OPENAI,
                    capabilities=[ModelCapability.CHAT],
                    context_window=128000,
                    max_output_tokens=4096,
                    pricing={"input_per_1m": 10.0, "output_per_1m": 30.0},
                ),
            ]

    def _build_payload(self, request: ChatCompletionRequest, stream: bool) -> dict[str, Any]:
        """Build request payload for OpenAI API."""
        payload = {
            "model": request.model,
            "messages": [msg.model_dump(exclude_none=True) for msg in request.messages],
            "stream": stream,
        }
        
        if request.max_tokens is not None:
            payload["max_tokens"] = request.max_tokens
        if request.temperature is not None:
            payload["temperature"] = request.temperature
        if request.top_p is not None:
            payload["top_p"] = request.top_p
        if request.stop:
            payload["stop"] = request.stop
        if request.tools:
            payload["tools"] = request.tools
        if request.tool_choice is not None:
            payload["tool_choice"] = request.tool_choice
        if request.response_format:
            payload["response_format"] = request.response_format
        if request.presence_penalty is not None:
            payload["presence_penalty"] = request.presence_penalty
        if request.frequency_penalty is not None:
            payload["frequency_penalty"] = request.frequency_penalty
        
        return {k: v for k, v in payload.items() if v is not None}

    async def chat_completion(
        self,
        request: ChatCompletionRequest,
    ) -> ChatCompletionResponse:
        client = await self._ensure_client()
        
        payload = self._build_payload(request, stream=False)
        headers = self._get_headers()
        
        response = await client.post(
            f"{self.base_url}/v1/chat/completions",
            json=payload,
            headers=headers,
        )
        response.raise_for_status()
        
        return self._convert_response(response.json(), request.model)

    async def chat_completion_stream(
        self,
        request: ChatCompletionRequest,
    ) -> AsyncIterator[ChatCompletionChunk]:
        client = await self._ensure_client()
        
        payload = self._build_payload(request, stream=True)
        payload["stream_options"] = {"include_usage": True}
        
        headers = self._get_headers()
        
        async with client.stream(
            "POST",
            f"{self.base_url}/v1/chat/completions",
            json=payload,
            headers=headers,
        ) as response:
            response.raise_for_status()
            
            async for line in response.aiter_lines():
                if not line or not line.startswith("data: "):
                    continue
                
                data = line[6:]  # Remove "data: "
                if data == "[DONE]":
                    break
                
                try:
                    chunk_data = json.loads(data)
                except json.JSONDecodeError:
                    continue
                
                chunk = self._convert_chunk(chunk_data, request.model)
                if chunk:
                    yield chunk

    async def health_check(self) -> bool:
        try:
            client = await self._ensure_client()
            response = await client.get(
                f"{self.base_url}/v1/models",
                headers=self._get_headers(),
                timeout=5.0,
            )
            return response.status_code == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._owns_client and self._http_client:
            await self._http_client.aclose()
            self._http_client = None