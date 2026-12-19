"""Google Gemini provider adapter."""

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


class GeminiAdapter(BaseProvider):
    """Native Google Gemini API adapter."""

    def __init__(self, config: ProviderConfig, http_client: httpx.AsyncClient | None = None):
        super().__init__(config)
        self._http_client = http_client
        self._owns_client = http_client is None

    @property
    def provider_type(self) -> ProviderType:
        return ProviderType.GEMINI

    @property
    def base_url(self) -> str:
        return self.config.base_url or "https://generativelanguage.googleapis.com"

    def _get_headers(self) -> dict[str, str]:
        return {
            "Content-Type": "application/json",
        }

    def _get_params(self) -> dict[str, str]:
        return {"key": self.config.api_key}

    def _convert_messages(self, messages: list[ChatMessage]) -> tuple[list[dict[str, Any]], str | None]:
        """Convert OpenAI-style messages to Gemini format."""
        gemini_messages = []
        system_instruction = None
        
        for msg in messages:
            role = msg.role
            content = msg.content
            
            if role == "system":
                if isinstance(content, str):
                    system_instruction = content
                elif isinstance(content, list):
                    for part in content:
                        if part.get("type") == "text":
                            system_instruction = part["text"]
            elif role == "user":
                if isinstance(content, str):
                    gemini_messages.append({"role": "user", "parts": [{"text": content}]})
                elif isinstance(content, list):
                    parts = []
                    for part in content:
                        if part.get("type") == "text":
                            parts.append({"text": part["text"]})
                    if parts:
                        gemini_messages.append({"role": "user", "parts": parts})
            elif role == "assistant":
                if isinstance(content, str):
                    gemini_messages.append({"role": "model", "parts": [{"text": content}]})
                elif isinstance(content, list):
                    parts = []
                    for part in content:
                        if part.get("type") == "text":
                            parts.append({"text": part["text"]})
                    if parts:
                        gemini_messages.append({"role": "model", "parts": parts})
        
        return gemini_messages, system_instruction

    def _convert_tools(self, tools: list[dict[str, Any]] | None) -> list[dict[str, Any]] | None:
        """Convert OpenAI-style tools to Gemini format."""
        if not tools:
            return None
        
        gemini_tools = []
        for tool in tools:
            if tool.get("type") == "function":
                fn = tool["function"]
                gemini_tools.append({
                    "function_declarations": [{
                        "name": fn["name"],
                        "description": fn.get("description", ""),
                        "parameters": fn.get("parameters", {"type": "object", "properties": {}}),
                    }]
                })
        return gemini_tools if gemini_tools else None

    def _convert_response(self, response: dict[str, Any], model: str) -> ChatCompletionResponse:
        """Convert Gemini response to unified format."""
        candidates = response.get("candidates", [])
        if not candidates:
            raise ValueError("No candidates in Gemini response")
        
        candidate = candidates[0]
        content = candidate.get("content", {})
        parts = content.get("parts", [])
        
        text_content = ""
        tool_calls = []
        
        for part in parts:
            if "text" in part:
                text_content += part["text"]
            elif "function_call" in part:
                fc = part["function_call"]
                tool_calls.append({
                    "id": f"call_{os.urandom(8).hex()}",
                    "type": "function",
                    "function": {
                        "name": fc.get("name", ""),
                        "arguments": json.dumps(fc.get("args", {})),
                    },
                })
        
        message = ChatMessage(
            role="assistant",
            content=text_content if text_content else "",
            tool_calls=tool_calls or None,
        )
        
        finish_reason = candidate.get("finishReason", "STOP").lower()
        if finish_reason == "max_tokens":
            finish_reason = "length"
        elif finish_reason == "safety":
            finish_reason = "content_filter"
        
        usage = response.get("usageMetadata", {})
        
        return ChatCompletionResponse(
            id=f"gemini_{os.urandom(8).hex()}",
            created=int(time.time()),
            model=model,
            choices=[Choice(
                index=0,
                message=message,
                finish_reason=finish_reason,
            )],
            usage=Usage(
                prompt_tokens=usage.get("promptTokenCount", 0),
                completion_tokens=usage.get("candidatesTokenCount", 0),
                total_tokens=usage.get("totalTokenCount", 0),
            ),
        )

    def _convert_chunk(self, chunk_data: dict[str, Any], model: str) -> ChatCompletionChunk | None:
        """Convert Gemini streaming chunk to unified format."""
        candidates = chunk_data.get("candidates", [])
        if not candidates:
            return None
        
        candidate = candidates[0]
        content = candidate.get("content", {})
        parts = content.get("parts", [])
        
        text_content = ""
        for part in parts:
            if "text" in part:
                text_content += part["text"]
        
        finish_reason = candidate.get("finishReason")
        if finish_reason:
            finish_reason = finish_reason.lower()
            if finish_reason == "max_tokens":
                finish_reason = "length"
            elif finish_reason == "safety":
                finish_reason = "content_filter"
        
        if not text_content and not finish_reason:
            return None
        
        return ChatCompletionChunk(
            id=f"gemini_{os.urandom(8).hex()}",
            created=int(time.time()),
            model=model,
            choices=[{
                "index": 0,
                "delta": {"content": text_content} if text_content else {},
                "finish_reason": finish_reason,
            }],
        )

    async def _ensure_client(self) -> httpx.AsyncClient:
        if self._http_client is None:
            self._http_client = httpx.AsyncClient(
                timeout=httpx.Timeout(self.config.timeout or 60.0),
                limits=httpx.Limits(max_connections=20),
            )
        return self._http_client

    async def list_models(self) -> list[ModelInfo]:
        """List available models from Gemini."""
        try:
            client = await self._ensure_client()
            response = await client.get(
                f"{self.base_url}/v1beta/models",
                params=self._get_params(),
                headers=self._get_headers(),
            )
            response.raise_for_status()
            data = response.json()
            
            models = []
            for m in data.get("models", []):
                model_id = m.get("name", "").replace("models/", "")
                # Filter for Gemini models
                if "gemini" in model_id.lower():
                    # Determine context window and pricing based on model name
                    if "1.5-pro" in model_id:
                        ctx = 2000000
                        pricing = {"input_per_1m": 3.5, "output_per_1m": 10.5}
                    elif "1.5-flash" in model_id:
                        ctx = 1000000
                        pricing = {"input_per_1m": 0.075, "output_per_1m": 0.3}
                    elif "1.0-pro" in model_id:
                        ctx = 32768
                        pricing = {"input_per_1m": 0.5, "output_per_1m": 1.5}
                    else:
                        ctx = 32768
                        pricing = {}
                    
                    models.append(ModelInfo(
                        id=model_id,
                        name=model_id,
                        provider=ProviderType.GEMINI,
                        capabilities=[ModelCapability.CHAT],
                        context_window=ctx,
                        max_output_tokens=8192,
                        pricing=pricing,
                    ))
            return models
        except Exception:
            # Fallback static models
            return [
                ModelInfo(
                    id="gemini-1.5-pro",
                    name="Gemini 1.5 Pro",
                    provider=ProviderType.GEMINI,
                    capabilities=[ModelCapability.CHAT],
                    context_window=2000000,
                    max_output_tokens=8192,
                    pricing={"input_per_1m": 3.5, "output_per_1m": 10.5},
                ),
                ModelInfo(
                    id="gemini-1.5-flash",
                    name="Gemini 1.5 Flash",
                    provider=ProviderType.GEMINI,
                    capabilities=[ModelCapability.CHAT],
                    context_window=1000000,
                    max_output_tokens=8192,
                    pricing={"input_per_1m": 0.075, "output_per_1m": 0.3},
                ),
                ModelInfo(
                    id="gemini-1.0-pro",
                    name="Gemini 1.0 Pro",
                    provider=ProviderType.GEMINI,
                    capabilities=[ModelCapability.CHAT],
                    context_window=32768,
                    max_output_tokens=8192,
                    pricing={"input_per_1m": 0.5, "output_per_1m": 1.5},
                ),
            ]

    def _build_payload(self, request: ChatCompletionRequest) -> dict[str, Any]:
        """Build request payload for Gemini API."""
        messages, system_instruction = self._convert_messages(request.messages)
        tools = self._convert_tools(request.tools)
        
        payload = {
            "contents": messages,
            "generationConfig": {
                "maxOutputTokens": request.max_tokens or 8192,
                "temperature": request.temperature if request.temperature is not None else 1.0,
                "topP": request.top_p,
            },
        }
        
        if system_instruction:
            payload["systemInstruction"] = {"parts": [{"text": system_instruction}]}
        if tools:
            payload["tools"] = tools
        if request.stop:
            payload["generationConfig"]["stopSequences"] = (
                request.stop if isinstance(request.stop, list) else [request.stop]
            )
        
        # Remove None values from generationConfig
        payload["generationConfig"] = {
            k: v for k, v in payload["generationConfig"].items() if v is not None
        }
        
        return payload

    async def chat_completion(
        self,
        request: ChatCompletionRequest,
    ) -> ChatCompletionResponse:
        client = await self._ensure_client()
        
        payload = self._build_payload(request)
        
        response = await client.post(
            f"{self.base_url}/v1beta/models/{request.model}:generateContent",
            json=payload,
            params=self._get_params(),
            headers=self._get_headers(),
        )
        response.raise_for_status()
        
        return self._convert_response(response.json(), request.model)

    async def chat_completion_stream(
        self,
        request: ChatCompletionRequest,
    ) -> AsyncIterator[ChatCompletionChunk]:
        client = await self._ensure_client()
        
        payload = self._build_payload(request)
        
        async with client.stream(
            "POST",
            f"{self.base_url}/v1beta/models/{request.model}:streamGenerateContent",
            json=payload,
            params=self._get_params(),
            headers=self._get_headers(),
        ) as response:
            response.raise_for_status()
            
            async for line in response.aiter_lines():
                if not line.strip():
                    continue
                
                try:
                    chunk_data = json.loads(line)
                except json.JSONDecodeError:
                    continue
                
                chunk = self._convert_chunk(chunk_data, request.model)
                if chunk:
                    yield chunk

    async def health_check(self) -> bool:
        try:
            client = await self._ensure_client()
            response = await client.get(
                f"{self.base_url}/v1beta/models",
                params=self._get_params(),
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