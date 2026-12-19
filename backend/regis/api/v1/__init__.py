"""API v1 router."""

from __future__ import annotations

from fastapi import APIRouter

from regis.api.v1 import (
    agents,
    api_keys,
    assets,
    attempt_tokens,
    audit_logs,
    auth,
    assessments,
    chat,
    dictionary,
    health,
    idempotency,
    knowledge_graph,
    model_providers,
    notifications,
    organizations,
    projects,
    provider_credentials,
    scopes,
    search,
    skills,
    tasks,
    usage,
    usage_records,
    users,
    webhooks,
    events,
    openai_facade,
)

api_router = APIRouter()

api_router.include_router(health.router, tags=["health"])
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
api_router.include_router(organizations.router, prefix="/organizations", tags=["organizations"])
api_router.include_router(projects.router, prefix="/projects", tags=["projects"])
api_router.include_router(api_keys.router, prefix="/projects/{project_id}/api-keys", tags=["api-keys"])
api_router.include_router(audit_logs.router, prefix="/projects/{project_id}/audit-logs", tags=["audit-logs"])
api_router.include_router(idempotency.router, prefix="/projects/{project_id}/idempotency", tags=["idempotency"])
api_router.include_router(chat.router, tags=["chat"])
api_router.include_router(usage.router, tags=["usage"])
api_router.include_router(scopes.router, tags=["scopes"])
api_router.include_router(scopes.approval_router, tags=["approval-requests"])
api_router.include_router(scopes.audit_router, tags=["audit-verification"])
api_router.include_router(notifications.router, tags=["notifications"])
api_router.include_router(provider_credentials.router, tags=["provider-credentials"])
api_router.include_router(skills.router, prefix="/projects/{project_id}/skills", tags=["skills"])
api_router.include_router(tasks.router, prefix="/projects/{project_id}/tasks", tags=["tasks"])
api_router.include_router(events.router, tags=["events"])
api_router.include_router(openai_facade.router, tags=["openai-facade"])
api_router.include_router(agents.router, prefix="/projects/{project_id}/agents", tags=["agents"])
api_router.include_router(assets.router, prefix="/projects/{project_id}/assets", tags=["assets"])
api_router.include_router(assessments.router, prefix="/projects/{project_id}/assessments", tags=["assessments"])
api_router.include_router(webhooks.router, tags=["webhooks"])
api_router.include_router(usage_records.router, prefix="/projects/{project_id}/usage", tags=["usage-records"])
api_router.include_router(attempt_tokens.router, prefix="/projects/{project_id}/attempt-tokens", tags=["attempt-tokens"])

# Knowledge/Dictionary/Search APIs
api_router.include_router(dictionary.router, tags=["dictionary"])
api_router.include_router(search.router, tags=["search"])
api_router.include_router(knowledge_graph.router, tags=["knowledge-graph"])