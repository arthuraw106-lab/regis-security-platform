"""Usage tracking and billing models."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import StrEnum

# Type aliases for common columns
from typing import Annotated, Any

from sqlalchemy import (
    DECIMAL,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    func,
)
from sqlalchemy import (
    Enum as SQLEnum,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from regis.core.ids import new_id
from regis.db.session import Base

UUID7PK = Annotated[str, mapped_column(PG_UUID(as_uuid=False), primary_key=True, default=new_id)]
UUID7FK = Annotated[str, mapped_column(PG_UUID(as_uuid=False), ForeignKey("users.id", ondelete="CASCADE"))]
ProjectFK = Annotated[str, mapped_column(PG_UUID(as_uuid=False), ForeignKey("projects.id", ondelete="CASCADE"))]
ApiKeyFK = Annotated[str, mapped_column(PG_UUID(as_uuid=False), ForeignKey("api_keys.id", ondelete="CASCADE"))]
CreatedAt = Annotated[datetime, mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)]
UpdatedAt = Annotated[datetime, mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)]


class TimestampMixin:
    """Mixin for created_at/updated_at columns."""

    created_at: Mapped[CreatedAt]
    updated_at: Mapped[UpdatedAt]


class UsageEventType(StrEnum):
    """Type of usage event."""

    CHAT_COMPLETION = "chat_completion"
    EMBEDDING = "embedding"
    IMAGE_GENERATION = "image_generation"
    AUDIO_TRANSCRIPTION = "audio_transcription"
    MODERATION = "moderation"


class BillingPeriod(StrEnum):
    """Billing period for invoices."""

    HOURLY = "hourly"
    DAILY = "daily"
    MONTHLY = "monthly"


class UsageEvent(Base, TimestampMixin):
    """Individual usage event for billing/analytics."""

    __tablename__ = "usage_events"

    id: Mapped[UUID7PK]
    project_id: Mapped[ProjectFK] = mapped_column(index=True)
    user_id: Mapped[UUID7FK] = mapped_column(index=True)
    api_key_id: Mapped[ApiKeyFK] = mapped_column(index=True)

    # Event details
    event_type: Mapped[UsageEventType] = mapped_column(
        SQLEnum(UsageEventType), index=True
    )
    model: Mapped[str] = mapped_column(String(100), index=True)
    provider: Mapped[str] = mapped_column(String(50), index=True)

    # Token usage
    prompt_tokens: Mapped[int] = mapped_column(default=0)
    completion_tokens: Mapped[int] = mapped_column(default=0)
    total_tokens: Mapped[int] = mapped_column(default=0, index=True)

    # Cost tracking (USD)
    prompt_cost_usd: Mapped[Decimal] = mapped_column(DECIMAL(18, 8), default=0)
    completion_cost_usd: Mapped[Decimal] = mapped_column(DECIMAL(18, 8), default=0)
    total_cost_usd: Mapped[Decimal] = mapped_column(DECIMAL(18, 8), default=0, index=True)

    # Request metadata
    latency_ms: Mapped[int] = mapped_column(default=0)
    status: Mapped[str] = mapped_column(String(50), default="success", index=True)
    error_message: Mapped[str | None] = mapped_column(Text)

    # Request context
    request_metadata: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    response_metadata: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)

    # Timestamp
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )

    __table_args__ = (
        Index("ix_usage_events_project_occurred", "project_id", "occurred_at"),
        Index("ix_usage_events_user_occurred", "user_id", "occurred_at"),
        Index("ix_usage_events_model_occurred", "model", "occurred_at"),
        Index("ix_usage_events_status_occurred", "status", "occurred_at"),
    )

    def __repr__(self) -> str:
        return f"<UsageEvent {self.id} {self.model} ${self.total_cost_usd}>"


class ProjectBudget(Base, TimestampMixin):
    """Project budget configuration and tracking."""

    __tablename__ = "project_budgets"

    id: Mapped[UUID7PK]
    project_id: Mapped[ProjectFK] = mapped_column(unique=True, index=True)

    # Budget limits
    total_budget_usd: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), nullable=True)
    monthly_budget_usd: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), nullable=True)
    daily_budget_usd: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), nullable=True)

    # Current usage (reset periods)
    current_month_spent_usd: Mapped[Decimal] = mapped_column(DECIMAL(18, 8), default=0)
    current_day_spent_usd: Mapped[Decimal] = mapped_column(DECIMAL(18, 8), default=0)
    last_month_reset: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    last_day_reset: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # Alerts
    alert_threshold_pct: Mapped[int] = mapped_column(default=80)  # Alert at 80%
    alert_webhook_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    alert_emails: Mapped[list[str]] = mapped_column(JSONB, default=list)

    # Hard limits
    hard_limit_enabled: Mapped[bool] = mapped_column(default=True)
    hard_limit_action: Mapped[str] = mapped_column(
        String(50), default="reject"
    )  # reject, allow, notify

    def __repr__(self) -> str:
        return f"<ProjectBudget {self.project_id} total={self.total_budget_usd}>"


class Invoice(Base, TimestampMixin):
    """Generated invoice for a billing period."""

    __tablename__ = "invoices"

    id: Mapped[UUID7PK]
    project_id: Mapped[ProjectFK] = mapped_column(index=True)
    user_id: Mapped[UUID7FK] = mapped_column(index=True)

    # Period
    period: Mapped[BillingPeriod] = mapped_column(SQLEnum(BillingPeriod), index=True)
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)

    # Amounts
    subtotal_usd: Mapped[Decimal] = mapped_column(DECIMAL(18, 2), default=0)
    tax_usd: Mapped[Decimal] = mapped_column(DECIMAL(18, 2), default=0)
    total_usd: Mapped[Decimal] = mapped_column(DECIMAL(18, 2), default=0, index=True)
    currency: Mapped[str] = mapped_column(String(3), default="USD")

    # Status
    status: Mapped[str] = mapped_column(
        String(50), default="pending", index=True
    )  # pending, paid, failed, voided
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    payment_method: Mapped[str | None] = mapped_column(String(50), nullable=True)
    payment_reference: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # Details
    line_items: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    invoice_metadata: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)

    __table_args__ = (
        Index("ix_invoices_project_period", "project_id", "period_start"),
        Index("ix_invoices_status_period", "status", "period_start"),
    )

    def __repr__(self) -> str:
        return f"<Invoice {self.id} ${self.total_usd} {self.status}>"


class WebhookEvent(Base, TimestampMixin):
    """Webhook delivery tracking for async notifications."""

    __tablename__ = "webhook_events"

    id: Mapped[UUID7PK]
    project_id: Mapped[ProjectFK] = mapped_column(index=True)
    event_type: Mapped[str] = mapped_column(String(50), index=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)

    # Delivery
    url: Mapped[str] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(50), default="pending", index=True)
    attempts: Mapped[int] = mapped_column(default=0)
    max_attempts: Mapped[int] = mapped_column(default=5)
    last_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True, nullable=True)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Response
    response_status: Mapped[int | None] = mapped_column(nullable=True)
    response_body: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (
        Index("ix_webhook_events_next_retry", "next_retry_at", "status"),
    )

    def __repr__(self) -> str:
        return f"<WebhookEvent {self.id} {self.event_type} {self.status}>"