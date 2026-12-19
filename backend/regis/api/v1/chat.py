"""Chat completions endpoint - OpenAI-compatible API for LLM inference."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING, Annotated, Any

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from regis.api.deps import get_db
from regis.api.schemas import (
    ChatCompletionChunk,
    ChatCompletionRequest,
    ChatCompletionResponse,
    ChatMessage,
    Choice,
    ModelsResponse,
    Usage,
)
from regis.core.logging_setup import get_logger
from regis.db.models import ApiKey, Project
from regis.db.models_usage import UsageEventType
from regis.db.session import UnitOfWork
from regis.providers import (
    ChatCompletionChunk as ProviderChatChunk,
)
from regis.providers import (
    ChatCompletionRequest as ProviderChatRequest,
)
from regis.providers import (
    ChatCompletionResponse as ProviderChatResponse,
)
from regis.providers import (
    ChatMessage as ProviderChatMessage,
)
from regis.providers import (
    ProviderError,
    ProviderUnavailableError,
    RateLimitError,
)
from regis.providers.registry import get_registry
from regis.services import UsageTracker

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

router = APIRouter(prefix="/chat", tags=["chat"])
logger = get_logger(__name__)


async def get_api_key_project(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    authorization: str | None = Header(default=None),
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> tuple[ApiKey, Project]:
    """Extract and validate API key from Authorization or X-API-Key header."""
    api_key_str = None

    if authorization and authorization.startswith("Bearer "):
        api_key_str = authorization[7:]
    elif x_api_key:
        api_key_str = x_api_key

    if not api_key_str:
        raise HTTPException(status_code=401, detail="Missing API key")

    from regis.core.security import hash_api_key

    key_hash = hash_api_key(api_key_str)

    result = await db.execute(
        select(ApiKey).where(ApiKey.key_hash == key_hash, ApiKey.is_active)
    )
    api_key = result.scalar_one_or_none()

    if not api_key:
        raise HTTPException(status_code=401, detail="Invalid API key")

    # Get project
    project_result = await db.execute(
        select(Project).where(Project.id == api_key.project_id, Project.is_active)
    )
    project = project_result.scalar_one_or_none()

    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # Check budget
    if project.budget_usd is not None and project.budget_used_usd >= project.budget_usd:
        raise HTTPException(status_code=402, detail="Project budget exceeded")

    # Set request state for audit logging
    request.state.project_id = str(api_key.project_id)
    request.state.user_id = str(api_key.user_id)
    request.state.api_key_id = str(api_key.id)

    return api_key, project


def _convert_request(api_request: ChatCompletionRequest) -> ProviderChatRequest:
    """Convert API request to provider request."""
    messages = [
        ProviderChatMessage(
            role=msg.role,
            content=msg.content,
            name=msg.name,
            tool_calls=msg.tool_calls,
            tool_call_id=msg.tool_call_id,
        )
        for msg in api_request.messages
    ]

    return ProviderChatRequest(
        model=api_request.model,
        messages=messages,
        temperature=api_request.temperature,
        top_p=api_request.top_p,
        max_tokens=api_request.max_tokens,
        stream=api_request.stream,
        stop=api_request.stop,
        presence_penalty=api_request.presence_penalty,
        frequency_penalty=api_request.frequency_penalty,
        response_format=api_request.response_format,
        tools=api_request.tools,
        tool_choice=api_request.tool_choice,
        user=api_request.user,
    )


def _convert_chunk(provider_chunk: ProviderChatChunk) -> ChatCompletionChunk:
    """Convert provider chunk to API schema chunk."""
    choices = []
    for choice in provider_chunk.choices:
        choices.append({
            "index": choice.get("index", 0),
            "delta": choice.get("delta", {}),
            "finish_reason": choice.get("finish_reason"),
        })

    # Convert provider Usage to API Usage if present
    api_usage = None
    if provider_chunk.usage:
        from regis.api.schemas import Usage as APIUsage
        api_usage = APIUsage(
            prompt_tokens=provider_chunk.usage.prompt_tokens,
            completion_tokens=provider_chunk.usage.completion_tokens,
            total_tokens=provider_chunk.usage.total_tokens,
        )

    return ChatCompletionChunk(
        id=provider_chunk.id,
        object=provider_chunk.object,
        created=provider_chunk.created,
        model=provider_chunk.model,
        choices=choices,
        usage=api_usage,
    )


def _convert_response(provider_response: ProviderChatResponse) -> ChatCompletionResponse:
    """Convert provider response to API schema."""
    choices = []
    for choice in provider_response.choices:
        message = choice.message
        # Validate role is one of the expected values
        role = message.role
        if role not in ("system", "user", "assistant", "tool"):
            role = "assistant"

        api_message = ChatMessage(
            role=role,
            content=message.content,
            name=message.name,
            tool_calls=message.tool_calls,
            tool_call_id=message.tool_call_id,
        )
        choices.append(Choice(
            index=choice.index,
            message=api_message,
            finish_reason=choice.finish_reason,
        ))

    return ChatCompletionResponse(
        id=provider_response.id,
        object=provider_response.object,
        created=provider_response.created,
        model=provider_response.model,
        choices=choices,
        usage=Usage(
            prompt_tokens=provider_response.usage.prompt_tokens,
            completion_tokens=provider_response.usage.completion_tokens,
            total_tokens=provider_response.usage.total_tokens,
        ),
        system_fingerprint=provider_response.system_fingerprint,
    )


def _calculate_cost(usage: Any, model: str, project: Project) -> float:
    """Calculate cost based on token usage and model pricing."""
    # Default pricing per 1M tokens (can be overridden per model)
    pricing = {
        "default": {"input": 1.00, "output": 3.00},  # $1/$3 per 1M
    }
    model_pricing = pricing.get(model, pricing["default"])

    input_cost = (usage.prompt_tokens / 1_000_000) * model_pricing["input"]
    output_cost = (usage.completion_tokens / 1_000_000) * model_pricing["output"]
    return input_cost + output_cost


def _estimate_cost(request: ChatCompletionRequest, model: str, project: Project) -> float:
    """Estimate cost for budget pre-check based on request parameters."""
    # Rough estimation: ~1.3 tokens per word for prompt, max_tokens for completion
    prompt_words = sum(len(str(msg.content).split()) for msg in request.messages)
    estimated_prompt_tokens = int(prompt_words * 1.3)
    estimated_completion_tokens = request.max_tokens or 100

    # Default pricing per 1M tokens
    pricing = {
        "default": {"input": 1.00, "output": 3.00},
    }
    model_pricing = pricing.get(model, pricing["default"])

    input_cost = (estimated_prompt_tokens / 1_000_000) * model_pricing["input"]
    output_cost = (estimated_completion_tokens / 1_000_000) * model_pricing["output"]
    return input_cost + output_cost


async def _log_usage_new(
    db: AsyncSession,
    project: Project,
    api_key: ApiKey,
    model: str,
    provider: str,
    usage: Any,
    cost: float,
    latency_ms: float,
    status: str,
    error: str | None = None,
) -> None:
    """Log usage using new UsageTracker service."""
    async with UnitOfWork() as uow:
        tracker = UsageTracker(uow)
        await tracker.record_event(
            project_id=project.id,
            user_id=api_key.user_id,
            api_key_id=api_key.id,
            event_type=UsageEventType.CHAT_COMPLETION,
            model=model,
            provider=provider,
            prompt_tokens=usage.prompt_tokens if usage else 0,
            completion_tokens=usage.completion_tokens if usage else 0,
            latency_ms=int(latency_ms),
            status=status,
            error_message=error,
        )


@router.post(
    "/completions",
    response_model=ChatCompletionResponse,
    status_code=status.HTTP_200_OK,
)
async def chat_completion(
    request: ChatCompletionRequest,
    http_request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    auth: tuple[ApiKey, Project] = Depends(get_api_key_project),
) -> ChatCompletionResponse:
    """OpenAI-compatible chat completion endpoint."""
    api_key, project = auth
    start_time = time.time()

    registry = get_registry()

    # Select provider for the model
    provider_instance = await registry.select_provider(request.model)
    if not provider_instance:
        raise HTTPException(
            status_code=404,
            detail=f"No provider available for model: {request.model}",
        )

    provider = provider_instance.provider
    provider_config = provider_instance.config

    # Check budget before processing request
    async with UnitOfWork() as uow:
        tracker = UsageTracker(uow)
        estimated_cost = _estimate_cost(request, request.model, project)
        from decimal import Decimal
        exceeded, message = await tracker.check_budget_exceeded(project.id, Decimal(str(estimated_cost)))
        if exceeded:
            raise HTTPException(status_code=402, detail=f"Budget exceeded: {message}")

    # Convert request
    provider_request = _convert_request(request)

    try:
        # Execute completion
        provider_response = await provider.chat_completion(provider_request)

        latency_ms = (time.time() - start_time) * 1000

        # Calculate cost
        cost = _calculate_cost(provider_response.usage, request.model, project)

        # Log usage
        await _log_usage_new(
            db, project, api_key, request.model, provider_config.id, provider_response.usage, cost, latency_ms, "success"
        )

        # Record metrics
        registry.record_request(provider_config.id, latency_ms, True)

        # Convert provider response to API schema
        return _convert_response(provider_response)

    except RateLimitError as e:
        latency_ms = (time.time() - start_time) * 1000
        registry.record_request(provider_config.id, latency_ms, False)
        await _log_usage_new(
            db, project, api_key, request.model, provider_config.id, None, 0, latency_ms, "rate_limited", str(e)
        )
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded",
            headers={"Retry-After": str(int(e.retry_after or 60))},
        )

    except ProviderUnavailableError as e:
        latency_ms = (time.time() - start_time) * 1000
        registry.record_request(provider_config.id, latency_ms, False)
        await _log_usage_new(
            db, project, api_key, request.model, provider_config.id, None, 0, latency_ms, "unavailable", str(e)
        )
        raise HTTPException(status_code=503, detail="Model temporarily unavailable")

    except ProviderError as e:
        latency_ms = (time.time() - start_time) * 1000
        registry.record_request(provider_config.id, latency_ms, False)
        await _log_usage_new(
            db, project, api_key, request.model, provider_config.id, None, 0, latency_ms, "error", str(e)
        )
        if e.retryable:
            raise HTTPException(status_code=503, detail="Provider error, please retry")
        raise HTTPException(status_code=500, detail="Provider error")

    except Exception as e:
        latency_ms = (time.time() - start_time) * 1000
        registry.record_request(provider_config.id, latency_ms, False)
        await _log_usage_new(
            db, project, api_key, request.model, provider_config.id, None, 0, latency_ms, "exception", str(e)
        )
        logger.exception("Chat completion failed")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post(
    "/completions/stream",
    status_code=status.HTTP_200_OK,
)
async def chat_completion_stream(
    request: ChatCompletionRequest,
    http_request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    auth: tuple[ApiKey, Project] = Depends(get_api_key_project),
) -> StreamingResponse:
    """OpenAI-compatible streaming chat completion endpoint."""
    api_key, project = auth

    registry = get_registry()

    provider_instance = await registry.select_provider(request.model)
    if not provider_instance:
        raise HTTPException(
            status_code=404,
            detail=f"No provider available for model: {request.model}",
        )

    provider = provider_instance.provider
    provider_config = provider_instance.config

    # Check budget before processing request
    async with UnitOfWork() as uow:
        tracker = UsageTracker(uow)
        exceeded, message = await tracker.check_budget_exceeded(project.id)
        if exceeded:
            raise HTTPException(status_code=402, detail=f"Budget exceeded: {message}")

    provider_request = _convert_request(request)

    from regis.core.logging_setup import get_logger
    logger = get_logger(__name__)

    logger.info(f"Streaming request: model={request.model}, provider={provider_config.id}")

    async def generate() -> AsyncIterator[str]:
        from regis.core.logging_setup import get_logger
        logger = get_logger(__name__)
        start_time = time.time()
        success = True
        total_prompt_tokens = 0
        total_completion_tokens = 0

        try:
            logger.info("Starting streaming generation")
            logger.info(f"Provider: {provider}, has stream: {hasattr(provider, 'chat_completion_stream')}")
            chunk_count = 0
            stream = provider.chat_completion_stream(provider_request)
            logger.info(f"Stream object: {stream}, type: {type(stream)}")
            async for provider_chunk in stream:
                chunk_count += 1
                logger.debug(f"Got provider chunk #{chunk_count}: {provider_chunk.id}, choices: {len(provider_chunk.choices)}")
                # Convert provider chunk to API schema chunk
                api_chunk = _convert_chunk(provider_chunk)
                logger.debug(f"Yielding api_chunk: {api_chunk.id}")
                yield f"data: {api_chunk.model_dump_json(exclude_none=True)}\n\n"

                # Accumulate usage from chunks (last chunk has usage)
                if provider_chunk.usage:
                    total_prompt_tokens = provider_chunk.usage.prompt_tokens
                    total_completion_tokens = provider_chunk.usage.completion_tokens

            logger.info(f"Streaming generation complete after {chunk_count} chunks, sending [DONE]")
            # Send [DONE] marker
            yield "data: [DONE]\n\n"

        except Exception:
            success = False
            latency_ms = (time.time() - start_time) * 1000
            registry.record_request(provider_config.id, latency_ms, False)
            logger.exception("Streaming completion failed")
            error_chunk = ChatCompletionChunk(
                id=f"err-{int(time.time() * 1000)}",
                created=int(time.time()),
                model=request.model,
                choices=[{"index": 0, "delta": {}, "finish_reason": "error"}],
            )
            yield f"data: {error_chunk.model_dump_json()}\n\n"
            yield "data: [DONE]\n\n"

        finally:
            if success:
                latency_ms = (time.time() - start_time) * 1000
                registry.record_request(provider_config.id, latency_ms, True)

                # Log usage for streaming
                from regis.db.models_usage import UsageEventType
                from regis.db.session import UnitOfWork
                from regis.services import UsageTracker
                from regis.core.logging_setup import get_logger

                logger = get_logger(__name__)
                try:
                    async with UnitOfWork() as uow:
                        tracker = UsageTracker(uow)
                        await tracker.record_event(
                            project_id=project.id,
                            user_id=api_key.user_id,
                            api_key_id=api_key.id,
                            event_type=UsageEventType.CHAT_COMPLETION,
                            model=request.model,
                            provider=provider_config.id,
                            prompt_tokens=total_prompt_tokens,
                            completion_tokens=total_completion_tokens,
                            latency_ms=int(latency_ms),
                            status="success",
                        )
                except Exception as e:
                    logger.warning("Failed to log streaming usage", error=str(e))

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/models", response_model=ModelsResponse)
async def list_models(
    http_request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    auth: tuple[ApiKey, Project] = Depends(get_api_key_project),
) -> ModelsResponse:
    """List available models across all providers."""
    registry = get_registry()

    all_models = []
    seen_ids = set()

    for instance in registry.list_providers():
        try:
            models = await instance.provider.list_models()
            for model in models:
                if model.id not in seen_ids:
                    seen_ids.add(model.id)
                    all_models.append({
                        "id": model.id,
                        "object": "model",
                        "created": int(time.time()),
                        "owned_by": instance.config.id,
                        "permission": [],
                        "root": model.id,
                        "parent": None,
                        "capabilities": [c.value for c in model.capabilities],
                        "context_window": model.context_window,
                        "max_output_tokens": model.max_output_tokens,
                        "pricing": model.pricing,
                    })
        except Exception:
            logger.warning(f"Failed to list models from {instance.config.id}")
            continue

    return ModelsResponse(data=all_models)