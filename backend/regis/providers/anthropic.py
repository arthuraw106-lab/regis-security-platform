"""Anthropic native provider adapter."""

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


class AnthropicAdapter(BaseProvider):
    """Native Anthropic API adapter."""

    def __init__(self, config: ProviderConfig, http_client: httpx.AsyncClient | None = None):
        super().__init__(config)
        self._http_client = http_client
        self._owns_client = http_client is None

    @property
    def provider_type(self) -> ProviderType:
        return ProviderType.ANTHROPIC

    @property
    def base_url(self) -> str:
        return self.config.base_url or "https://api.anthropic.com"

    def _get_headers(self) -> dict[str, str]:
        return {
            "x-api-key": self.config.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }

    def _convert_messages(self, messages: list[ChatMessage]) -> tuple[str | None, list[dict[str, Any]]]:
        """Convert OpenAI-style messages to Anthropic format."""
        system_parts = []
        anthropic_messages = []
        
        for msg in messages:
            role = msg.role
            content = msg.content
            
            if role == "system":
                if isinstance(content, str):
                    system_parts.append(content)
                elif isinstance(content, list):
                    for part in content:
                        if part.get("type") == "text":
                            system_parts.append(part["text"])
            elif role in ("user", "assistant"):
                anthropic_messages.append({"role": role, "content": content})
        
        system_prompt = "\n\n".join(system_parts) if system_parts else None
        return system_prompt, anthropic_messages

    def _convert_tools(self, tools: list[dict[str, Any]] | None) -> list[dict[str, Any]] | None:
        """Convert OpenAI-style tools to Anthropic format."""
        if not tools:
            return None
        
        anthropic_tools = []
        for tool in tools:
            if tool.get("type") == "function":
                fn = tool["function"]
                anthropic_tools.append({
                    "name": fn["name"],
                    "description": fn.get("description", ""),
                    "input_schema": fn.get("parameters", {"type": "object", "properties": {}}),
                })
        return anthropic_tools if anthropic_tools else None

    def _convert_response(self, response: dict[str, Any], model: str) -> ChatCompletionResponse:
        """Convert Anthropic response to unified format."""
        content = response.get("content", [])
        text_content = ""
        tool_calls = []
        
        for block in content:
            if block.get("type") == "text":
                text_content += block.get("text", "")
            elif block.get("type") == "tool_use":
                tool_calls.append({
                    "id": block.get("id"),
                    "type": "function",
                    "function": {
                        "name": block.get("name"),
                        "arguments": json.dumps(block.get("input", {})),
                    },
                })
        
        message = ChatMessage(role="assistant", content=text_content if text_content else "", tool_calls=tool_calls or None)
        
        return ChatCompletionResponse(
            id=response.get("id", f"msg_{os.urandom(8).hex()}"),
            created=int(time.time()),
            model=model,
            choices=[Choice(
                index=0,
                message=message,
                finish_reason=response.get("stop_reason", "stop"),
            )],
            usage=Usage(
                prompt_tokens=response.get("usage", {}).get("input_tokens", 0),
                completion_tokens=response.get("usage", {}).get("output_tokens", 0),
                total_tokens=response.get("usage", {}).get("input_tokens", 0) + 
                               response.get("usage", {}).get("output_tokens", 0),
            ),
        )

    def _convert_chunk(self, event: dict[str, Any], model: str) -> ChatCompletionChunk | None:
        """Convert Anthropic streaming event to unified chunk format."""
        if event.get("type") == "content_block_delta":
            delta = event.get("delta", {})
            if delta.get("type") == "text_delta":
                return ChatCompletionChunk(
                    id=event.get("message_id", ""),
                    created=int(time.time()),
                    model=model,
                    choices=[{
                        "index": 0,
                        "delta": {"content": delta.get("text", "")},
                        "finish_reason": None,
                    }],
                )
        elif event.get("type") == "message_delta":
            delta = event.get("delta", {})
            stop_reason = delta.get("stop_reason")
            return ChatCompletionChunk(
                id=event.get("message", {}).get("id", ""),
                created=int(time.time()),
                model=model,
                choices=[{
                    "index": 0,
                    "delta": {},
                    "finish_reason": stop_reason or "stop",
                }],
            )
        return None

    async def _ensure_client(self) -> httpx.AsyncClient:
        if self._http_client is None:
            self._http_client = httpx.AsyncClient(
                timeout=httpx.Timeout(self.config.timeout or 60.0),
                limits=httpx.Limits(max_connections=20),
            )
        return self._http_client

    async def list_models(self) -> list[ModelInfo]:
        """List available models (static for Anthropic)."""
        return [
            ModelInfo(
                id="claude-3-5-sonnet-20241022",
                name="Claude 3.5 Sonnet",
                provider=ProviderType.ANTHROPIC,
                capabilities=[ModelCapability.CHAT],
                context_window=200000,
                max_output_tokens=8192,
                pricing={"input_per_1m": 3.0, "output_per_1m": 15.0},
            ),
            ModelInfo(
                id="claude-3-5-haiku-20241022",
                name="Claude 3.5 Haiku",
                provider=ProviderType.ANTHROPIC,
                capabilities=[ModelCapability.CHAT],
                context_window=200000,
                max_output_tokens=8192,
                pricing={"input_per_1m": 0.8, "output_per_1m": 4.0},
            ),
            ModelInfo(
                id="claude-3-opus-20240229",
                name="Claude 3 Opus",
                provider=ProviderType.ANTHROPIC,
                capabilities=[ModelCapability.CHAT],
                context_window=200000,
                max_output_tokens=4096,
                pricing={"input_per_1m": 15.0, "output_per_1m": 75.0},
            ),
        ]

    async def chat_completion(
        self,
        request: ChatCompletionRequest,
    ) -> ChatCompletionResponse:
        client = await self._ensure_client()
        
        system_prompt, messages = self._convert_messages(request.messages)
        tools = self._convert_tools(request.tools)
        
        payload = {
            "model": request.model,
            "messages": messages,
            "max_tokens": request.max_tokens or 4096,
            "temperature": request.temperature if request.temperature is not None else 1.0,
            "top_p": request.top_p,
            "stream": False,
        }
        
        if system_prompt:
            payload["system"] = system_prompt
        if tools:
            payload["tools"] = tools
        if request.stop:
            payload["stop_sequences"] = request.stop if isinstance(request.stop, list) else [request.stop]
        
        headers = self._get_headers()
        
        response = await client.post(
            f"{self.base_url}/v1/messages",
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
        
        system_prompt, messages = self._convert_messages(request.messages)
        tools = self._convert_tools(request.tools)
        
        payload = {
            "model": request.model,
            "messages": messages,
            "max_tokens": request.max_tokens or 4096,
            "temperature": request.temperature if request.temperature is not None else 1.0,
            "top_p": request.top_p,
            "stream": True,
        }
        
        if system_prompt:
            payload["system"] = system_prompt
        if tools:
            payload["tools"] = tools
        if request.stop:
            payload["stop_sequences"] = request.stop if isinstance(request.stop, list) else [request.stop]
        
        headers = self._get_headers()
        
        async with client.stream(
            "POST",
            f"{self.base_url}/v1/messages",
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
                    event = json.loads(data)
                except json.JSONDecodeError:
                    continue
                
                chunk = self._convert_chunk(event, request.model)
                if chunk:
                    yield chunk

    async def health_check(self) -> bool:
        try:
            client = await self._ensure_client()
            response = await client.get(f"{self.base_url}/v1/models", headers=self._get_headers(), timeout=5.0)
            return response.status_code == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._owns_client and self._http_client:
            await self._http_client.aclose()
            self._http_client = None