"""OpenAI-compatible facade for Hermes integration.

This provides a /v1 endpoint that mimics OpenAI's API for use with Hermes
and other OpenAI-compatible clients.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from regis.api.deps import get_api_key, get_current_user, get_db
from regis.core.ids import new_id
from regis.db.session import UnitOfWork
from regis.providers import (
    ChatCompletionRequest,
    ChatMessage,
    Gateway,
    get_gateway,
)
from regis.providers.registry import get_registry
from regis.services.usage import UsageTracker
from regis.db.models import ApiKey
from regis.db import UsageEventType
from uuid import UUID


router = APIRouter(prefix="/v1", tags=["openai-facade"])


security = HTTPBearer(auto_error=False)


class OpenAIChatRequest(BaseModel):
    """OpenAI-compatible chat completion request."""

    model: str
    messages: list[dict[str, Any]]
    temperature: float | None = None
    top_p: float | None = None
    max_tokens: int | None = None
    stream: bool = False
    stop: list[str] | str | None = None
    presence_penalty: float | None = None
    frequency_penalty: float | None = None
    user: str | None = None
    tools: list[dict[str, Any]] | None = None
    tool_choice: str | dict[str, Any] | None = None
    response_format: dict[str, Any] | None = None


async def get_current_user_or_api_key(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(security)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Any:
    """Authenticate with either JWT (Bearer) or API key."""
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    auth_header = credentials.credentials
    
    # Try API key first (Bearer with regis_ prefix)
    if auth_header.startswith("regis_"):
        return await get_api_key(request, f"Bearer {auth_header}", None, db)
    
    # Try JWT token
    try:
        return await get_current_user(credentials, db)
    except Exception:
        pass
    
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid token",
        headers={"WWW-Authenticate": "Bearer"},
    )


@router.post("/chat/completions", summary="OpenAI-compatible chat completions")
async def openai_chat_completions(
    request: Request,
    body: OpenAIChatRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    auth: Annotated[Any, Depends(get_current_user_or_api_key)],
):
    """OpenAI-compatible chat completions endpoint.
    
    Accepts both JWT (Bearer) and API key (Authorization: Bearer regis_xxx) authentication.
    Uses Gateway with fallback, rate limiting, and refusal detection.
    """
    # Convert to internal request format
    messages = [ChatMessage(**msg) for msg in body.messages]
    
    chat_request = ChatCompletionRequest(
        model=body.model,
        messages=messages,
        temperature=body.temperature,
        top_p=body.top_p,
        max_tokens=body.max_tokens,
        stream=body.stream,
        stop=body.stop,
        presence_penalty=body.presence_penalty,
        frequency_penalty=body.frequency_penalty,
        user=body.user,
        tools=body.tools,
        tool_choice=body.tool_choice,
        response_format=body.response_format,
    )
    
    # Get project_id from auth
    if hasattr(auth, 'project_id'):
        project_id = auth.project_id
    elif hasattr(auth, 'id') and isinstance(auth, ApiKey):
        project_id = auth.project_id
    else:
        # JWT user - need to get project from request state or query param
        project_id = getattr(request.state, 'project_id', None)
        if not project_id:
            raise HTTPException(status_code=400, detail="Project ID required for user authentication")
    
    # Use Gateway for chat completion (with fallback, rate limiting, refusal detection)
    gateway = get_gateway()
    registry = get_registry()
    provider_instance = await registry.select_provider(body.model)
    
    try:
        if body.stream:
            # Streaming response
            async def generate():
                async for chunk in gateway.chat_completion_stream(chat_request):
                    # Convert to OpenAI streaming format
                    yield f"data: {chunk.model_dump_json(exclude_none=True)}\n\n"
                yield "data: [DONE]\n\n"
            
            return StreamingResponse(
                generate(),
                media_type="text/event-stream",
                headers={
                    "Cache-Control": "no-cache",
                    "Connection": "keep-alive",
                    "X-Accel-Buffering": "no",
                },
            )
        else:
            # Non-streaming response via gateway
            response = await gateway.chat_completion(chat_request)
            
            # Find which provider was used (for usage tracking)
            # The gateway doesn't expose this directly, so we use registry
            config_id = provider_instance.config.id if provider_instance else "gateway"
            
            # Record usage
            usage_tracker = UsageTracker(db)
            if response.usage:
                # Get user_id and api_key_id from auth
                user_id = None
                api_key_id = None
                
                if isinstance(auth, ApiKey):
                    api_key_id = UUID(str(auth.id))
                elif hasattr(auth, 'id'):
                    # User object
                    user_id = UUID(str(auth.id))
                
                # Fallback for missing IDs (shouldn't happen in practice)
                if not user_id and not api_key_id:
                    user_id = new_id()
                    api_key_id = new_id()
                
                await usage_tracker.record_event(
                    project_id=project_id,
                    user_id=user_id,
                    api_key_id=api_key_id,
                    event_type=UsageEventType.CHAT_COMPLETION,
                    model=body.model,
                    provider=config_id,
                    prompt_tokens=response.usage.prompt_tokens,
                    completion_tokens=response.usage.completion_tokens,
                    latency_ms=0,  # not tracked in facade
                    status="success",
                )
            
            # Record request for load balancing
            if provider_instance:
                registry.record_request(provider_instance.config.id, 0, True)
            
            return response
            
    except Exception as e:
        if provider_instance:
            registry.record_request(provider_instance.config.id, 0, False)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/models", summary="List available models")
async def openai_list_models(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    auth: Annotated[Any, Depends(get_current_user_or_api_key)],
):
    """List all available models across all providers (OpenAI-compatible)."""
    registry = get_registry()
    providers = registry.list_providers(enabled_only=True)
    
    models = []
    for instance in providers:
        provider = instance.provider
        try:
            provider_models = await provider.list_models()
            for m in provider_models:
                models.append({
                    "id": m.id,
                    "object": "model",
                    "created": int(m.metadata.get("created", 0)) if m.metadata else 0,
                    "owned_by": m.provider.value,
                    "permission": [],
                    "root": m.id,
                    "parent": None,
                })
        except Exception:
            # Provider might not support list_models
            pass
    
    return {
        "object": "list",
        "data": models,
    }


@router.get("/models/{model_id}", summary="Get model info")
async def openai_get_model(
    model_id: str,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    auth: Annotated[Any, Depends(get_current_user_or_api_key)],
):
    """Get model information (OpenAI-compatible)."""
    registry = get_registry()
    providers = registry.get_providers_for_model(model_id, healthy_only=False)
    
    if not providers:
        raise HTTPException(status_code=404, detail=f"Model not found: {model_id}")
    
    # Get model info from first provider
    provider = providers[0].provider
    try:
        models = await provider.list_models()
        model = next((m for m in models if m.id == model_id), None)
        if model:
            return {
                "id": model.id,
                "object": "model",
                "created": int(model.metadata.get("created", 0)) if model.metadata else 0,
                "owned_by": model.provider.value,
                "permission": [],
                "root": model.id,
                "parent": None,
            }
    except Exception:
        pass
    
    # Fallback
    return {
        "id": model_id,
        "object": "model",
        "created": 0,
        "owned_by": "unknown",
        "permission": [],
        "root": model_id,
        "parent": None,
    }