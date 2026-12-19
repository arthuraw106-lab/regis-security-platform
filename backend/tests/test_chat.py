"""Tests for chat completions endpoints."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from regis.api.v1.chat import _convert_request, _convert_response
from regis.providers import (
    ChatCompletionRequest as ProviderChatRequest,
    ChatCompletionResponse as ProviderChatResponse,
    ChatMessage as ProviderChatMessage,
    Choice as ProviderChoice,
    Usage as ProviderUsage,
    ChatCompletionChunk as ProviderChatChunk,
)
from regis.api.schemas import ChatCompletionRequest, ChatMessage


class TestChatSchemas:
    """Test request/response conversion."""

    def test_convert_request_basic(self) -> None:
        """Test basic request conversion."""
        api_request = ChatCompletionRequest(
            model="gpt-4",
            messages=[
                ChatMessage(role="user", content="Hello"),
                ChatMessage(role="assistant", content="Hi there!"),
            ],
            temperature=0.7,
            max_tokens=100,
            stream=False,
        )

        provider_request = _convert_request(api_request)

        assert isinstance(provider_request, ProviderChatRequest)
        assert provider_request.model == "gpt-4"
        assert len(provider_request.messages) == 2
        assert provider_request.messages[0].role == "user"
        assert provider_request.messages[0].content == "Hello"
        assert provider_request.messages[1].role == "assistant"
        assert provider_request.messages[1].content == "Hi there!"
        assert provider_request.temperature == 0.7
        assert provider_request.max_tokens == 100
        assert provider_request.stream is False

    def test_convert_request_with_tools(self) -> None:
        """Test request conversion with tools."""
        api_request = ChatCompletionRequest(
            model="gpt-4",
            messages=[ChatMessage(role="user", content="What's the weather?")],
            tools=[{"type": "function", "function": {"name": "get_weather"}}],
            tool_choice="auto",
        )

        provider_request = _convert_request(api_request)

        assert provider_request.tools is not None
        assert len(provider_request.tools) == 1
        assert provider_request.tool_choice == "auto"

    def test_convert_response_basic(self) -> None:
        """Test basic response conversion."""
        provider_response = ProviderChatResponse(
            id="chatcmpl-123",
            object="chat.completion",
            created=1234567890,
            model="gpt-4",
            choices=[
                ProviderChoice(
                    index=0,
                    message=ProviderChatMessage(
                        role="assistant",
                        content="Hello! How can I help?",
                    ),
                    finish_reason="stop",
                )
            ],
            usage=ProviderUsage(
                prompt_tokens=10,
                completion_tokens=5,
                total_tokens=15,
            ),
        )

        api_response = _convert_response(provider_response)

        from regis.api.schemas import ChatCompletionResponse
        assert isinstance(api_response, ChatCompletionResponse)
        assert api_response.id == "chatcmpl-123"
        assert api_response.model == "gpt-4"
        assert len(api_response.choices) == 1
        assert api_response.choices[0].message.role == "assistant"
        assert api_response.choices[0].message.content == "Hello! How can I help?"
        assert api_response.choices[0].finish_reason == "stop"
        assert api_response.usage.prompt_tokens == 10
        assert api_response.usage.completion_tokens == 5
        assert api_response.usage.total_tokens == 15


@pytest.fixture
def api_key_headers(api_key) -> dict:
    """Return headers with valid API key."""
    return {"Authorization": f"Bearer {api_key.key}"}


@pytest.fixture
def api_key_no_budget_headers(api_key_no_budget) -> dict:
    """Return headers with API key for project without budget."""
    return {"Authorization": f"Bearer {api_key_no_budget.key}"}


@pytest.fixture
def member_token_headers(member_token) -> dict:
    """Return headers with JWT token."""
    return {"Authorization": f"Bearer {member_token}"}


class TestChatCompletionEndpoint:
    """Test /chat/completions endpoint."""

    def test_chat_completion_missing_auth(self, client: AsyncClient) -> None:
        """Test chat completion without auth."""
        import asyncio
        response = asyncio.run(client.post(
            "/api/v1/chat/completions",
            json={"model": "gpt-4", "messages": [{"role": "user", "content": "Hi"}]},
        ))
        assert response.status_code == 401

    def test_chat_completion_invalid_api_key(self, client: AsyncClient) -> None:
        """Test chat completion with invalid API key."""
        import asyncio
        response = asyncio.run(client.post(
            "/api/v1/chat/completions",
            headers={"Authorization": "Bearer invalid_key"},
            json={"model": "gpt-4", "messages": [{"role": "user", "content": "Hi"}]},
        ))
        assert response.status_code == 401

    def test_chat_completion_no_provider(self, client: AsyncClient, api_key_headers: dict) -> None:
        """Test chat completion when no provider available."""
        import asyncio
        with patch("regis.api.v1.chat.get_registry") as mock_get_registry:
            mock_registry = MagicMock()
            mock_registry.select_provider = AsyncMock(return_value=None)
            mock_get_registry.return_value = mock_registry

            response = asyncio.run(client.post(
                "/api/v1/chat/completions",
                headers=api_key_headers,
                json={"model": "unknown-model", "messages": [{"role": "user", "content": "Hi"}]},
            ))
            assert response.status_code == 404
            assert "No provider available" in response.json()["detail"]

    def test_chat_completion_success(
        self,
        client: AsyncClient,
        api_key_headers: dict,
        setup_provider_registry,
    ) -> None:
        """Test successful chat completion."""
        import asyncio

        # The stub provider should work
        response = asyncio.run(client.post(
            "/api/v1/chat/completions",
            headers=api_key_headers,
            json={
                "model": "stub-model",
                "messages": [{"role": "user", "content": "Hi"}],
                "temperature": 0.7,
            },
        ))

        assert response.status_code == 200
        data = response.json()
        assert "id" in data
        assert data["model"] == "stub-model"
        assert len(data["choices"]) == 1
        assert "usage" in data

    def test_chat_completion_budget_exceeded(
        self,
        client: AsyncClient,
        api_key_headers: dict,
        setup_provider_registry,
    ) -> None:
        """Test chat completion when budget exceeded."""
        import asyncio

        # Use a project without budget (api_key_no_budget should have budget=0)
        with patch("regis.api.v1.chat.UnitOfWork") as mock_uow_class:
            mock_uow = AsyncMock()
            mock_uow.__aenter__ = AsyncMock(return_value=mock_uow)
            mock_uow.__aexit__ = AsyncMock(return_value=None)

            mock_tracker = MagicMock()
            mock_tracker.check_budget_exceeded = AsyncMock(return_value=(True, "Budget exceeded"))
            mock_uow_class.return_value = mock_uow

            with patch("regis.api.v1.chat.UsageTracker", return_value=mock_tracker):
                response = asyncio.run(client.post(
                    "/api/v1/chat/completions",
                    headers=api_key_headers,
                    json={"model": "stub-model", "messages": [{"role": "user", "content": "Hi"}]},
                ))

        assert response.status_code == 402
        assert "Budget exceeded" in response.json()["detail"]


class TestChatCompletionStream:
    """Test /chat/completions/stream endpoint."""

    def test_stream_missing_auth(self, client: AsyncClient) -> None:
        """Test streaming without auth."""
        import asyncio
        response = asyncio.run(client.post(
            "/api/v1/chat/completions/stream",
            json={"model": "gpt-4", "messages": [{"role": "user", "content": "Hi"}]},
        ))
        assert response.status_code == 401

    def test_stream_success(
        self,
        client: AsyncClient,
        api_key_headers: dict,
        setup_provider_registry,
    ) -> None:
        """Test successful streaming."""
        import asyncio

        response = asyncio.run(client.post(
            "/api/v1/chat/completions/stream",
            headers=api_key_headers,
            json={"model": "stub-model", "messages": [{"role": "user", "content": "Hi"}]},
        ))

        assert response.status_code == 200
        assert "text/event-stream" in response.headers.get("content-type", "")

        # Parse SSE response
        content = response.text
        assert "data: " in content
        assert "[DONE]" in content


class TestOpenAIFacade:
    """Test /v1/chat/completions OpenAI-compatible facade."""

    def test_openai_chat_missing_auth(self, client: AsyncClient) -> None:
        """Test OpenAI facade without auth."""
        import asyncio
        response = asyncio.run(client.post(
            "/api/v1/v1/chat/completions",
            json={"model": "gpt-4", "messages": [{"role": "user", "content": "Hi"}]},
        ))
        assert response.status_code == 401

    def test_openai_chat_invalid_token(self, client: AsyncClient) -> None:
        """Test OpenAI facade with invalid token."""
        import asyncio
        response = asyncio.run(client.post(
            "/api/v1/v1/chat/completions",
            headers={"Authorization": "Bearer invalid_token"},
            json={"model": "gpt-4", "messages": [{"role": "user", "content": "Hi"}]},
        ))
        assert response.status_code == 401

    def test_openai_chat_success(
        self,
        client: AsyncClient,
        api_key_headers: dict,
        setup_provider_registry,
    ) -> None:
        """Test OpenAI facade success."""
        import asyncio
        from regis.providers import ChatCompletionResponse, Choice, ChatMessage as ProviderChatMessage, Usage as ProviderUsage

        with patch("regis.api.v1.openai_facade.get_gateway") as mock_get_gateway:
            mock_gateway = MagicMock()
            mock_response = ChatCompletionResponse(
                id="chatcmpl-123",
                object="chat.completion",
                created=1234567890,
                model="stub-model",
                choices=[
                    Choice(
                        index=0,
                        message=ProviderChatMessage(role="assistant", content="Hello!"),
                        finish_reason="stop",
                    )
                ],
                usage=ProviderUsage(prompt_tokens=10, completion_tokens=5, total_tokens=15),
            )
            mock_gateway.chat_completion = AsyncMock(return_value=mock_response)
            mock_get_gateway.return_value = mock_gateway

            with patch("regis.api.v1.openai_facade.UnitOfWork") as mock_uow_class:
                mock_uow = AsyncMock()
                mock_uow.__aenter__ = AsyncMock(return_value=mock_uow)
                mock_uow.__aexit__ = AsyncMock(return_value=None)

                mock_tracker = MagicMock()
                mock_tracker.check_budget_exceeded = AsyncMock(return_value=(False, None))
                mock_tracker.record_event = AsyncMock()
                mock_uow_class.return_value = mock_uow

                with patch("regis.api.v1.openai_facade.UsageTracker", return_value=mock_tracker):
                    response = asyncio.run(client.post(
                        "/api/v1/v1/chat/completions",
                        headers=api_key_headers,
                        json={"model": "stub-model", "messages": [{"role": "user", "content": "Hi"}]},
                    ))

        assert response.status_code == 200
        data = response.json()
        assert data["id"] == "chatcmpl-123"
        assert data["choices"][0]["message"]["content"] == "Hello!"

    def test_openai_list_models(
        self,
        client: AsyncClient,
        api_key_headers: dict,
        setup_provider_registry,
    ) -> None:
        """Test OpenAI models listing."""
        import asyncio

        response = asyncio.run(client.get(
            "/api/v1/v1/models",
            headers=api_key_headers,
        ))

        assert response.status_code == 200
        data = response.json()
        assert data["object"] == "list"
        assert len(data["data"]) >= 1

    def test_openai_get_model(
        self,
        client: AsyncClient,
        api_key_headers: dict,
        setup_provider_registry,
    ) -> None:
        """Test OpenAI get model info."""
        import asyncio

        response = asyncio.run(client.get(
            "/api/v1/v1/models/stub-model",
            headers=api_key_headers,
        ))

        assert response.status_code == 200
        data = response.json()
        assert data["id"] == "stub-model"


class TestModelsEndpoint:
    """Test /chat/models endpoint."""

    def test_list_models_missing_auth(self, client: AsyncClient) -> None:
        """Test models listing without auth."""
        import asyncio
        response = asyncio.run(client.get("/api/v1/chat/models"))
        assert response.status_code == 401

    def test_list_models_success(
        self,
        client: AsyncClient,
        api_key_headers: dict,
        setup_provider_registry,
    ) -> None:
        """Test successful models listing."""
        import asyncio

        response = asyncio.run(client.get("/api/v1/chat/models", headers=api_key_headers))

        assert response.status_code == 200
        data = response.json()
        assert data["object"] == "list"
        assert len(data["data"]) >= 1