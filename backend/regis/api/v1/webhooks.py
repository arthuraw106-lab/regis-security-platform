"""Webhook API endpoints for event delivery configuration."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Query
from pydantic import BaseModel, Field, HttpUrl
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from regis.api.deps import get_current_user, get_db, verify_project_access
from regis.db.models import ProjectMember, User, Webhook

router = APIRouter(prefix="/projects/{project_id}/webhooks", tags=["webhooks"])


class WebhookCreate(BaseModel):
    """Request to create a webhook."""

    name: str = Field(..., min_length=1, max_length=200, description="Webhook name")
    url: HttpUrl = Field(..., description="Webhook endpoint URL")
    secret: str | None = Field(None, max_length=500, description="HMAC secret for signature verification")
    events: list[str] | None = Field(None, description="Event types to subscribe to (['*'] for all)")
    description: str | None = Field(None, description="Optional description")


class WebhookUpdate(BaseModel):
    """Request to update a webhook."""

    name: str | None = Field(None, min_length=1, max_length=200)
    url: HttpUrl | None = None
    secret: str | None = Field(None, max_length=500)
    events: list[str] | None = None
    description: str | None = None
    active: bool | None = None


class WebhookRead(BaseModel):
    """Webhook response (without secret)."""

    id: UUID
    name: str
    url: str
    events: list[str] | None
    active: bool
    description: str | None
    last_delivery_at: str | None
    last_delivery_status: int | None
    failure_count: int
    created_at: str
    updated_at: str

    class Config:
        from_attributes = True


class WebhookReadWithSecret(WebhookRead):
    """Webhook response including secret (for owner only)."""

    secret: str | None = None


@router.post(
    "",
    response_model=WebhookReadWithSecret,
    status_code=status.HTTP_201_CREATED,
    summary="Create webhook",
)
async def create_webhook(
    project_id: UUID,
    data: WebhookCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    project_access: ProjectMember = Depends(verify_project_access),
) -> Webhook:
    """Create a new webhook for the project."""
    # Only owners can manage webhooks
    if project_access.role != "owner":
        raise HTTPException(status_code=403, detail="Only project owners can manage webhooks")

    webhook = Webhook(
        id=new_id(),
        project_id=str(project_id),
        name=data.name,
        url=str(data.url),
        secret=data.secret,
        events=data.events,
        description=data.description,
        active=True,
    )
    db.add(webhook)
    await db.commit()
    await db.refresh(webhook)
    return webhook


@router.get("", response_model=list[WebhookRead], summary="List webhooks")
async def list_webhooks(
    project_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    project_access: ProjectMember = Depends(verify_project_access),
    active_only: bool = Query(True, description="Filter to active webhooks only"),
) -> list[Webhook]:
    """List all webhooks for the project."""
    stmt = select(Webhook).where(Webhook.project_id == str(project_id))
    if active_only:
        stmt = stmt.where(Webhook.active == True)  # noqa: E712
    result = await db.execute(stmt.order_by(Webhook.created_at.desc()))
    return list(result.scalars().all())


@router.get("/{webhook_id}", response_model=WebhookReadWithSecret, summary="Get webhook")
async def get_webhook(
    project_id: UUID,
    webhook_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    project_access: ProjectMember = Depends(verify_project_access),
) -> Webhook:
    """Get a webhook by ID (includes secret for owners)."""
    webhook = await db.get(Webhook, str(webhook_id))
    if not webhook or webhook.project_id != str(project_id):
        raise HTTPException(status_code=404, detail="Webhook not found")
    return webhook


@router.patch("/{webhook_id}", response_model=WebhookReadWithSecret, summary="Update webhook")
async def update_webhook(
    project_id: UUID,
    webhook_id: UUID,
    data: WebhookUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    project_access: ProjectMember = Depends(verify_project_access),
) -> Webhook:
    """Update a webhook."""
    if project_access.role != "owner":
        raise HTTPException(status_code=403, detail="Only project owners can manage webhooks")

    webhook = await db.get(Webhook, str(webhook_id))
    if not webhook or webhook.project_id != str(project_id):
        raise HTTPException(status_code=404, detail="Webhook not found")

    update_data = data.model_dump(exclude_unset=True)
    if "url" in update_data:
        update_data["url"] = str(update_data["url"])
    for field, value in update_data.items():
        setattr(webhook, field, value)

    await db.commit()
    await db.refresh(webhook)
    return webhook


@router.delete("/{webhook_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete webhook")
async def delete_webhook(
    project_id: UUID,
    webhook_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    project_access: ProjectMember = Depends(verify_project_access),
) -> None:
    """Delete a webhook."""
    if project_access.role != "owner":
        raise HTTPException(status_code=403, detail="Only project owners can manage webhooks")

    webhook = await db.get(Webhook, str(webhook_id))
    if not webhook or webhook.project_id != str(project_id):
        raise HTTPException(status_code=404, detail="Webhook not found")

    await db.delete(webhook)
    await db.commit()


@router.post("/{webhook_id}/test", summary="Test webhook delivery")
async def test_webhook(
    project_id: UUID,
    webhook_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    project_access: ProjectMember = Depends(verify_project_access),
) -> dict[str, str]:
    """Send a test payload to the webhook."""
    if project_access.role != "owner":
        raise HTTPException(status_code=403, detail="Only project owners can manage webhooks")

    webhook = await db.get(Webhook, str(webhook_id))
    if not webhook or webhook.project_id != str(project_id):
        raise HTTPException(status_code=404, detail="Webhook not found")

    from regis.core.outbox import WebhookDelivery
    delivery = WebhookDelivery()
    result = await delivery.deliver(
        webhook,
        {"event": "test", "message": "This is a test webhook from REGIS", "timestamp": datetime.now(UTC).isoformat()},
        {},
    )

    if result.success:
        webhook.last_delivery_at = datetime.now(UTC)
        webhook.last_delivery_status = result.status_code
        webhook.failure_count = 0
        await db.commit()
        return {"status": "success", "message": "Test webhook delivered successfully"}
    else:
        webhook.failure_count += 1
        webhook.last_delivery_status = result.status_code
        await db.commit()
        raise HTTPException(status_code=400, detail=f"Webhook test failed: {result.error}")


# Import at bottom to avoid circular imports
from regis.core.ids import new_id
from datetime import datetime, UTC