"""Stub provider for testing without real LLM APIs."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

from regis.providers import (
    BaseProvider,
    ChatCompletionChunk,
    ChatCompletionRequest,
    ChatCompletionResponse,
    Choice,
    ModelCapability,
    ModelInfo,
    ProviderConfig,
    Usage,
)

if TYPE_CHECKING:
    from collections.abc import AsyncIterator


class StubProvider(BaseProvider):
    """Stub provider that returns mock responses for testing."""

    def __init__(self, config: ProviderConfig):
        super().__init__(config)
        self._models = [
            ModelInfo(
                id="stub-model",
                name="Stub Model",
                provider=config.type,
                capabilities=[ModelCapability.CHAT],
                context_window=4096,
                max_output_tokens=2048,
                pricing={"input_per_1m": 0.0, "output_per_1m": 0.0},
            ),
            ModelInfo(
                id="nvidia/nvidia/nemotron-3-ultra-550b-a55b",
                name="Nemotron 3 Ultra",
                provider=config.type,
                capabilities=[ModelCapability.CHAT],
                context_window=4096,
                max_output_tokens=2048,
                pricing={"input_per_1m": 1.0, "output_per_1m": 3.0},
            ),
        ]

    async def list_models(self) -> list[ModelInfo]:
        return self._models

    async def chat_completion(
        self,
        request: ChatCompletionRequest,
    ) -> ChatCompletionResponse:
        """Return a mock chat completion response."""
        prompt_tokens = sum(len(str(msg.content).split()) for msg in request.messages)
        completion_tokens = min(request.max_tokens or 100, 100)

        response_text = "This is a stub response from the test provider."

        from regis.providers import ChatMessage

        return ChatCompletionResponse(
            id=f"cmpl-stub-{int(time.time() * 1000)}",
            created=int(time.time()),
            model=request.model,
            choices=[
                Choice(
                    index=0,
                    message=ChatMessage(
                        role="assistant",
                        content=response_text,
                    ),
                    finish_reason="stop",
                )
            ],
            usage=Usage(
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=prompt_tokens + completion_tokens,
            ),
            system_fingerprint="stub",
        )

    async def chat_completion_stream(
        self,
        request: ChatCompletionRequest,
    ) -> AsyncIterator[ChatCompletionChunk]:
        """Stream a mock response."""
        response_text = "This is a stub response from the test provider."
        words = response_text.split()

        prompt_tokens = sum(len(str(msg.content).split()) for msg in request.messages)
        completion_tokens = min(request.max_tokens or 100, len(words))

        for i, word in enumerate(words):
            is_last = i == len(words) - 1
            chunk = ChatCompletionChunk(
                id=f"cmpl-stub-{int(time.time() * 1000)}",
                created=int(time.time()),
                model=request.model,
                choices=[
                    {
                        "index": 0,
                        "delta": {"content": word + " "} if not is_last else {"content": word},
                        "finish_reason": "stop" if is_last else None,
                    }
                ],
                usage=Usage(
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    total_tokens=prompt_tokens + completion_tokens,
                ) if is_last else None,
            )
            yield chunk

    async def health_check(self) -> bool:
        return True

    async def close(self) -> None:
        pass