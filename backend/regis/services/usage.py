"""Usage tracking and billing service."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import and_, func, select

from regis.core.ids import new_id
from regis.core.logging_setup import get_logger
from regis.db import (
    BillingPeriod,
    Invoice,
    Project,
    ProjectBudget,
    UsageEvent,
    UsageEventType,
    WebhookEvent,
)

if TYPE_CHECKING:
    from uuid import UUID

    from regis.db.session import UnitOfWork

logger = get_logger(__name__)


# Default pricing per 1M tokens (USD)
DEFAULT_PRICING = {
    "gpt-4": {"input": 30.00, "output": 60.00},
    "gpt-4-turbo": {"input": 10.00, "output": 30.00},
    "gpt-3.5-turbo": {"input": 0.50, "output": 1.50},
    "claude-3-opus": {"input": 15.00, "output": 75.00},
    "claude-3-sonnet": {"input": 3.00, "output": 15.00},
    "claude-3-haiku": {"input": 0.25, "output": 1.25},
    "nvidia/nemotron-3-ultra": {"input": 1.00, "output": 3.00},
    "default": {"input": 1.00, "output": 3.00},
}


class UsageTracker:
    """Service for tracking usage events and costs."""

    def __init__(self, uow: UnitOfWork):
        self.uow = uow

    def _get_pricing(self, model: str) -> dict[str, float]:
        """Get pricing for a model."""
        model_lower = model.lower()
        for key, pricing in DEFAULT_PRICING.items():
            if key in model_lower:
                return pricing
        return DEFAULT_PRICING["default"]

    def _calculate_cost(
        self,
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
    ) -> tuple[Decimal, Decimal, Decimal]:
        """Calculate cost for token usage. Returns (prompt_cost, completion_cost, total_cost)."""
        pricing = self._get_pricing(model)

        prompt_cost = Decimal(str(prompt_tokens)) / Decimal("1000000") * Decimal(str(pricing["input"]))
        completion_cost = Decimal(str(completion_tokens)) / Decimal("1000000") * Decimal(str(pricing["output"]))

        # Round to 8 decimal places
        prompt_cost = prompt_cost.quantize(Decimal("0.00000001"), rounding=ROUND_HALF_UP)
        completion_cost = completion_cost.quantize(Decimal("0.00000001"), rounding=ROUND_HALF_UP)
        total_cost = (prompt_cost + completion_cost).quantize(Decimal("0.00000001"), rounding=ROUND_HALF_UP)

        return prompt_cost, completion_cost, total_cost

    async def record_event(
        self,
        project_id: UUID,
        user_id: UUID,
        api_key_id: UUID,
        event_type: UsageEventType,
        model: str,
        provider: str,
        prompt_tokens: int,
        completion_tokens: int,
        latency_ms: int,
        status: str = "success",
        error_message: str | None = None,
        request_metadata: dict[str, Any] | None = None,
        response_metadata: dict[str, Any] | None = None,
    ) -> UsageEvent:
        """Record a usage event and update project budget."""
        total_tokens = prompt_tokens + completion_tokens
        prompt_cost, completion_cost, total_cost = self._calculate_cost(model, prompt_tokens, completion_tokens)

        # Create usage event
        event = UsageEvent(
            id=new_id(),
            project_id=project_id,
            user_id=user_id,
            api_key_id=api_key_id,
            event_type=event_type,
            model=model,
            provider=provider,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            prompt_cost_usd=prompt_cost,
            completion_cost_usd=completion_cost,
            total_cost_usd=total_cost,
            latency_ms=latency_ms,
            status=status,
            error_message=error_message,
            request_metadata=request_metadata or {},
            response_metadata=response_metadata or {},
            occurred_at=datetime.now(UTC),
        )

        self.uow.session.add(event)

        # Update project budget
        await self._update_project_budget(project_id, total_cost)

        # Check budget alerts
        await self._check_budget_alerts(project_id)

        return event

    async def _update_project_budget(self, project_id: UUID, cost: Decimal) -> None:
        """Update project budget spent amounts."""
        # Get or create budget
        result = await self.uow.session.execute(
            select(ProjectBudget).where(ProjectBudget.project_id == project_id)
        )
        budget = result.scalar_one_or_none()

        now = datetime.now(UTC)

        if not budget:
            budget = ProjectBudget(
                id=new_id(),
                project_id=project_id,
                last_month_reset=now,
                last_day_reset=now,
                current_month_spent_usd=Decimal("0"),
                current_day_spent_usd=Decimal("0"),
            )
            self.uow.session.add(budget)

        # Ensure reset timestamps are initialized and timezone-aware
        if budget.last_month_reset is None:
            budget.last_month_reset = now
        elif budget.last_month_reset.tzinfo is None:
            budget.last_month_reset = budget.last_month_reset.replace(tzinfo=UTC)
            
        if budget.last_day_reset is None:
            budget.last_day_reset = now
        elif budget.last_day_reset.tzinfo is None:
            budget.last_day_reset = budget.last_day_reset.replace(tzinfo=UTC)
            
        if budget.current_month_spent_usd is None:
            budget.current_month_spent_usd = Decimal("0")
        if budget.current_day_spent_usd is None:
            budget.current_day_spent_usd = Decimal("0")

        # Reset monthly if needed
        if now - budget.last_month_reset >= timedelta(days=30):
            budget.current_month_spent_usd = Decimal("0")
            budget.last_month_reset = now

        # Reset daily if needed
        if now - budget.last_day_reset >= timedelta(days=1):
            budget.current_day_spent_usd = Decimal("0")
            budget.last_day_reset = now

        # Add cost
        budget.current_month_spent_usd += cost
        budget.current_day_spent_usd += cost

        # Also update the Project model's budget_used_usd for backward compatibility
        project_result = await self.uow.session.execute(
            select(Project).where(Project.id == project_id)
        )
        project = project_result.scalar_one_or_none()
        if project:
            project.budget_used_usd += float(cost)

    async def _check_budget_alerts(self, project_id: UUID) -> None:
        """Check if budget alerts should be triggered."""
        result = await self.uow.session.execute(
            select(ProjectBudget).where(ProjectBudget.project_id == project_id)
        )
        budget = result.scalar_one_or_none()
        if not budget:
            return

        # Check total budget
        if budget.total_budget_usd:
            pct = (budget.current_month_spent_usd / budget.total_budget_usd) * 100
            if pct >= budget.alert_threshold_pct:
                await self._trigger_alert(project_id, "budget_threshold", {
                    "budget_type": "total",
                    "spent_usd": float(budget.current_month_spent_usd),
                    "limit_usd": float(budget.total_budget_usd),
                    "percentage": float(pct),
                })

        # Check monthly budget
        if budget.monthly_budget_usd:
            pct = (budget.current_month_spent_usd / budget.monthly_budget_usd) * 100
            if pct >= budget.alert_threshold_pct:
                await self._trigger_alert(project_id, "budget_threshold", {
                    "budget_type": "monthly",
                    "spent_usd": float(budget.current_month_spent_usd),
                    "limit_usd": float(budget.monthly_budget_usd),
                    "percentage": float(pct),
                })

        # Check daily budget
        if budget.daily_budget_usd:
            pct = (budget.current_day_spent_usd / budget.daily_budget_usd) * 100
            if pct >= budget.alert_threshold_pct:
                await self._trigger_alert(project_id, "budget_threshold", {
                    "budget_type": "daily",
                    "spent_usd": float(budget.current_day_spent_usd),
                    "limit_usd": float(budget.daily_budget_usd),
                    "percentage": float(pct),
                })

    async def _trigger_alert(self, project_id: UUID, alert_type: str, data: dict[str, Any]) -> None:
        """Trigger a budget alert webhook."""
        result = await self.uow.session.execute(
            select(ProjectBudget).where(ProjectBudget.project_id == project_id)
        )
        budget = result.scalar_one_or_none()
        if not budget or not budget.alert_webhook_url:
            return

        # Create webhook event for async delivery
        webhook = WebhookEvent(
            id=new_id(),
            project_id=project_id,
            event_type=alert_type,
            payload={
                "project_id": str(project_id),
                "alert_type": alert_type,
                "timestamp": datetime.now(UTC).isoformat(),
                **data,
            },
            url=budget.alert_webhook_url,
            next_retry_at=datetime.now(UTC),
        )
        self.uow.session.add(webhook)

        logger.info("Budget alert triggered", project_id=str(project_id), type=alert_type, data=data)

    async def get_usage_summary(
        self,
        project_id: UUID,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> dict[str, Any]:
        """Get usage summary for a project."""
        project_id_str = str(project_id)
        query = select(
            func.sum(UsageEvent.prompt_tokens).label("prompt_tokens"),
            func.sum(UsageEvent.completion_tokens).label("completion_tokens"),
            func.sum(UsageEvent.total_tokens).label("total_tokens"),
            func.sum(UsageEvent.total_cost_usd).label("total_cost_usd"),
            func.count(UsageEvent.id).label("request_count"),
            func.avg(UsageEvent.latency_ms).label("avg_latency_ms"),
        ).where(UsageEvent.project_id == project_id_str)

        if start_date:
            query = query.where(UsageEvent.occurred_at >= start_date)
        if end_date:
            query = query.where(UsageEvent.occurred_at <= end_date)

        result = await self.uow.session.execute(query)
        row = result.one()

        # Get breakdown by model
        model_query = select(
            UsageEvent.model,
            func.sum(UsageEvent.total_tokens).label("tokens"),
            func.sum(UsageEvent.total_cost_usd).label("cost"),
            func.count(UsageEvent.id).label("count"),
        ).where(UsageEvent.project_id == project_id_str).group_by(UsageEvent.model)

        if start_date:
            model_query = model_query.where(UsageEvent.occurred_at >= start_date)
        if end_date:
            model_query = model_query.where(UsageEvent.occurred_at <= end_date)

        model_result = await self.uow.session.execute(model_query)
        by_model = [
            {
                "model": row.model,
                "tokens": row.tokens or 0,
                "cost_usd": float(row.cost or 0),
                "requests": row.count or 0,
            }
            for row in model_result
        ]

        # Get breakdown by provider
        provider_query = select(
            UsageEvent.provider,
            func.sum(UsageEvent.total_tokens).label("tokens"),
            func.sum(UsageEvent.total_cost_usd).label("cost"),
            func.count(UsageEvent.id).label("count"),
        ).where(UsageEvent.project_id == project_id_str).group_by(UsageEvent.provider)

        if start_date:
            provider_query = provider_query.where(UsageEvent.occurred_at >= start_date)
        if end_date:
            provider_query = provider_query.where(UsageEvent.occurred_at <= end_date)

        provider_result = await self.uow.session.execute(provider_query)
        by_provider = [
            {
                "provider": row.provider,
                "tokens": row.tokens or 0,
                "cost_usd": float(row.cost or 0),
                "requests": row.count or 0,
            }
            for row in provider_result
        ]

        return {
            "project_id": project_id_str,
            "period": {
                "start": start_date.isoformat() if start_date else None,
                "end": end_date.isoformat() if end_date else None,
            },
            "summary": {
                "prompt_tokens": row.prompt_tokens or 0,
                "completion_tokens": row.completion_tokens or 0,
                "total_tokens": row.total_tokens or 0,
                "total_cost_usd": float(row.total_cost_usd or 0),
                "request_count": row.request_count or 0,
                "avg_latency_ms": float(row.avg_latency_ms or 0),
            },
            "by_model": by_model,
            "by_provider": by_provider,
        }

    async def check_budget_exceeded(
        self,
        project_id: UUID,
        estimated_cost: Decimal | None = None,
    ) -> tuple[bool, str | None]:
        """Check if project has exceeded any budget limits, or would exceed with estimated cost."""
        result = await self.uow.session.execute(
            select(ProjectBudget).where(ProjectBudget.project_id == project_id)
        )
        budget = result.scalar_one_or_none()
        if not budget:
            return False, None

        now = datetime.now(UTC)

        # Current spent + estimated cost
        projected_month = budget.current_month_spent_usd + (estimated_cost or Decimal("0"))
        projected_day = budget.current_day_spent_usd + (estimated_cost or Decimal("0"))

        # Check total budget
        if budget.total_budget_usd is not None and projected_month >= budget.total_budget_usd:
            return True, f"Total budget would be exceeded: ${projected_month} / ${budget.total_budget_usd}"

        # Check monthly budget
        if budget.monthly_budget_usd is not None and projected_month >= budget.monthly_budget_usd:
            return True, f"Monthly budget would be exceeded: ${projected_month} / ${budget.monthly_budget_usd}"

        # Check daily budget
        if budget.daily_budget_usd is not None and projected_day >= budget.daily_budget_usd:
            return True, f"Daily budget would be exceeded: ${projected_day} / ${budget.daily_budget_usd}"

        return False, None


class InvoiceService:
    """Service for generating and managing invoices."""

    def __init__(self, uow: UnitOfWork):
        self.uow = uow

    async def generate_invoice(
        self,
        project_id: UUID,
        user_id: UUID,
        period: BillingPeriod,
        period_start: datetime,
        period_end: datetime,
    ) -> Invoice:
        """Generate an invoice for a billing period."""
        # Get usage for period
        query = select(
            func.sum(UsageEvent.total_cost_usd).label("total_cost"),
            func.count(UsageEvent.id).label("request_count"),
            UsageEvent.model,
            func.sum(UsageEvent.total_tokens).label("tokens"),
            func.sum(UsageEvent.total_cost_usd).label("model_cost"),
        ).where(
            and_(
                UsageEvent.project_id == project_id,
                UsageEvent.occurred_at >= period_start,
                UsageEvent.occurred_at < period_end,
            )
        ).group_by(UsageEvent.model)

        result = await self.uow.session.execute(query)
        rows = result.all()

        line_items = []
        subtotal = Decimal("0")
        for row in rows:
            cost = row.model_cost or Decimal("0")
            subtotal += cost
            line_items.append({
                "model": row.model,
                "tokens": row.tokens or 0,
                "requests": row.request_count or 0,
                "cost_usd": float(cost),
            })

        # Calculate tax (placeholder - implement based on jurisdiction)
        tax = Decimal("0")
        total = subtotal + tax

        invoice = Invoice(
            id=new_id(),
            project_id=project_id,
            user_id=user_id,
            period=period,
            period_start=period_start,
            period_end=period_end,
            subtotal_usd=subtotal.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
            tax_usd=tax.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
            total_usd=total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
            line_items=line_items,
            status="pending",
        )

        self.uow.session.add(invoice)
        return invoice


class WebhookService:
    """Service for delivering webhook events."""

    def __init__(self, uow: UnitOfWork):
        self.uow = uow

    async def deliver_pending(self, batch_size: int = 100) -> int:
        """Deliver pending webhook events. Returns number delivered."""
        import httpx

        now = datetime.now(UTC)
        result = await self.uow.session.execute(
            select(WebhookEvent).where(
                and_(
                    WebhookEvent.status.in_(["pending", "retrying"]),
                    WebhookEvent.next_retry_at <= now,
                )
            ).limit(batch_size)
        )
        webhooks = result.scalars().all()

        delivered = 0
        for webhook in webhooks:
            webhook.attempts += 1
            webhook.last_attempt_at = now

            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    response = await client.post(
                        webhook.url,
                        json=webhook.payload,
                        headers={"Content-Type": "application/json", "User-Agent": "REGIS-Webhook/1.0"},
                    )
                    webhook.response_status = response.status_code
                    webhook.response_body = response.text[:1000] if response.text else None

                if 200 <= response.status_code < 300:
                    webhook.status = "delivered"
                    webhook.delivered_at = now
                    delivered += 1
                else:
                    webhook.status = "retrying"
                    webhook.error_message = f"HTTP {response.status_code}"

            except httpx.TimeoutException:
                webhook.status = "retrying"
                webhook.error_message = "Timeout"
            except Exception as e:
                webhook.status = "retrying"
                webhook.error_message = str(e)

            # Schedule next retry with exponential backoff
            if webhook.status == "retrying":
                if webhook.attempts >= webhook.max_attempts:
                    webhook.status = "failed"
                else:
                    delay = min(2 ** webhook.attempts * 60, 3600)  # Max 1 hour
                    webhook.next_retry_at = now + timedelta(seconds=delay)

        return delivered