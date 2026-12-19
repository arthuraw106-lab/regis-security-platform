"""Usage accounting service for Gateway (UsageRecord model)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Any
from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from regis.core.ids import new_id
from regis.core.logging_setup import get_logger
from regis.db.models import (
    Model,
    ModelProvider,
    Project,
    UsageRecord,
)

logger = get_logger(__name__)


class UsageRecordService:
    """Service for recording and reconciling Gateway usage records."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def record_usage(
        self,
        project_id: str,
        provider_id: str,
        model_id: str,
        request_type: str,
        prompt_tokens: int,
        completion_tokens: int,
        total_tokens: int,
        latency_ms: int,
        status: str = "success",
        error_message: str | None = None,
        refusal_reason: str | None = None,
        refusal_details: dict[str, Any] | None = None,
        request_metadata: dict[str, Any] | None = None,
        response_metadata: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        task_run_id: str | None = None,
        attempt_id: str | None = None,
        occurred_at: datetime | None = None,
    ) -> UsageRecord:
        """Record a usage record with pricing from model registry."""
        # Get model pricing from registry
        model_result = await self.session.execute(
            select(Model).where(
                Model.project_id == project_id,
                Model.model_id == model_id,
            )
        )
        model = model_result.scalar_one_or_none()

        if model:
            input_price = model.input_price_per_1m_usd
            output_price = model.output_price_per_1m_usd
        else:
            # Fallback to default pricing
            input_price = Decimal("0")
            output_price = Decimal("0")

        # Calculate costs
        prompt_cost = (Decimal(str(prompt_tokens)) / Decimal("1000000")) * input_price
        completion_cost = (Decimal(str(completion_tokens)) / Decimal("1000000")) * output_price
        total_cost = prompt_cost + completion_cost

        # Round to 8 decimal places
        prompt_cost = prompt_cost.quantize(Decimal("0.00000001"), rounding=ROUND_HALF_UP)
        completion_cost = completion_cost.quantize(Decimal("0.00000001"), rounding=ROUND_HALF_UP)
        total_cost = total_cost.quantize(Decimal("0.00000001"), rounding=ROUND_HALF_UP)

        record = UsageRecord(
            id=new_id(),
            project_id=project_id,
            task_run_id=task_run_id,
            attempt_id=attempt_id,
            provider_id=provider_id,
            model_id=model_id,
            request_type=request_type,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            prompt_cost_usd=prompt_cost,
            completion_cost_usd=completion_cost,
            total_cost_usd=total_cost,
            input_price_per_1m_usd=input_price,
            output_price_per_1m_usd=output_price,
            latency_ms=latency_ms,
            status=status,
            error_message=error_message,
            refusal_reason=refusal_reason,
            refusal_details=refusal_details,
            request_metadata=request_metadata or {},
            response_metadata=response_metadata or {},
            idempotency_key=idempotency_key,
            occurred_at=occurred_at or datetime.now(UTC),
        )

        self.session.add(record)
        await self.session.flush()

        logger.info(
            "Usage recorded",
            project_id=project_id,
            provider_id=provider_id,
            model_id=model_id,
            tokens=total_tokens,
            cost_usd=float(total_cost),
            status=status,
        )

        return record

    async def get_usage_summary(
        self,
        project_id: str,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        provider_id: str | None = None,
        model_id: str | None = None,
    ) -> dict[str, Any]:
        """Get usage summary for a project."""
        query = select(
            func.sum(UsageRecord.prompt_tokens).label("prompt_tokens"),
            func.sum(UsageRecord.completion_tokens).label("completion_tokens"),
            func.sum(UsageRecord.total_tokens).label("total_tokens"),
            func.sum(UsageRecord.prompt_cost_usd).label("prompt_cost_usd"),
            func.sum(UsageRecord.completion_cost_usd).label("completion_cost_usd"),
            func.sum(UsageRecord.total_cost_usd).label("total_cost_usd"),
            func.count(UsageRecord.id).label("request_count"),
            func.avg(UsageRecord.latency_ms).label("avg_latency_ms"),
        ).where(UsageRecord.project_id == project_id)

        if start_date:
            query = query.where(UsageRecord.occurred_at >= start_date)
        if end_date:
            query = query.where(UsageRecord.occurred_at <= end_date)
        if provider_id:
            query = query.where(UsageRecord.provider_id == provider_id)
        if model_id:
            query = query.where(UsageRecord.model_id == model_id)

        result = await self.session.execute(query)
        row = result.one()

        # Breakdown by model
        model_query = select(
            UsageRecord.model_id,
            func.sum(UsageRecord.total_tokens).label("tokens"),
            func.sum(UsageRecord.total_cost_usd).label("cost"),
            func.count(UsageRecord.id).label("count"),
        ).where(UsageRecord.project_id == project_id).group_by(UsageRecord.model_id)

        if start_date:
            model_query = model_query.where(UsageRecord.occurred_at >= start_date)
        if end_date:
            model_query = model_query.where(UsageRecord.occurred_at <= end_date)
        if provider_id:
            model_query = model_query.where(UsageRecord.provider_id == provider_id)

        model_result = await self.session.execute(model_query)
        by_model = [
            {
                "model_id": r.model_id,
                "tokens": r.tokens or 0,
                "cost_usd": float(r.cost or 0),
                "requests": r.count or 0,
            }
            for r in model_result
        ]

        # Breakdown by provider
        provider_query = select(
            UsageRecord.provider_id,
            func.sum(UsageRecord.total_tokens).label("tokens"),
            func.sum(UsageRecord.total_cost_usd).label("cost"),
            func.count(UsageRecord.id).label("count"),
        ).where(UsageRecord.project_id == project_id).group_by(UsageRecord.provider_id)

        if start_date:
            provider_query = provider_query.where(UsageRecord.occurred_at >= start_date)
        if end_date:
            provider_query = provider_query.where(UsageRecord.occurred_at <= end_date)

        provider_result = await self.session.execute(provider_query)
        by_provider = [
            {
                "provider_id": r.provider_id,
                "tokens": r.tokens or 0,
                "cost_usd": float(r.cost or 0),
                "requests": r.count or 0,
            }
            for r in provider_result
        ]

        # Breakdown by status
        status_query = select(
            UsageRecord.status,
            func.count(UsageRecord.id).label("count"),
        ).where(UsageRecord.project_id == project_id).group_by(UsageRecord.status)

        if start_date:
            status_query = status_query.where(UsageRecord.occurred_at >= start_date)
        if end_date:
            status_query = status_query.where(UsageRecord.occurred_at <= end_date)

        status_result = await self.session.execute(status_query)
        by_status = {r.status: r.count or 0 for r in status_result}

        return {
            "project_id": project_id,
            "period": {
                "start": start_date.isoformat() if start_date else None,
                "end": end_date.isoformat() if end_date else None,
            },
            "summary": {
                "prompt_tokens": row.prompt_tokens or 0,
                "completion_tokens": row.completion_tokens or 0,
                "total_tokens": row.total_tokens or 0,
                "prompt_cost_usd": float(row.prompt_cost_usd or 0),
                "completion_cost_usd": float(row.completion_cost_usd or 0),
                "total_cost_usd": float(row.total_cost_usd or 0),
                "request_count": row.request_count or 0,
                "avg_latency_ms": float(row.avg_latency_ms or 0),
            },
            "by_model": by_model,
            "by_provider": by_provider,
            "by_status": by_status,
        }

    async def list_usage_records(
        self,
        project_id: str,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        provider_id: str | None = None,
        model_id: str | None = None,
        status: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[UsageRecord]:
        """List usage records with filters."""
        query = select(UsageRecord).where(UsageRecord.project_id == project_id)

        if start_date:
            query = query.where(UsageRecord.occurred_at >= start_date)
        if end_date:
            query = query.where(UsageRecord.occurred_at <= end_date)
        if provider_id:
            query = query.where(UsageRecord.provider_id == provider_id)
        if model_id:
            query = query.where(UsageRecord.model_id == model_id)
        if status:
            query = query.where(UsageRecord.status == status)

        query = query.order_by(UsageRecord.occurred_at.desc()).limit(limit).offset(offset)

        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def reconcile_with_provider(
        self,
        project_id: str,
        provider_id: str,
        start_date: datetime,
        end_date: datetime,
    ) -> dict[str, Any]:
        """Reconcile usage records with provider billing (placeholder for provider API integration)."""
        # This would fetch billing data from provider APIs and compare
        # For now, return local records for manual reconciliation
        records = await self.list_usage_records(
            project_id=project_id,
            provider_id=provider_id,
            start_date=start_date,
            end_date=end_date,
            limit=10000,
        )

        local_total = sum(r.total_cost_usd for r in records)
        local_tokens = sum(r.total_tokens for r in records)
        local_count = len(records)

        return {
            "project_id": project_id,
            "provider_id": provider_id,
            "period": {
                "start": start_date.isoformat(),
                "end": end_date.isoformat(),
            },
            "local": {
                "total_cost_usd": float(local_total),
                "total_tokens": local_tokens,
                "request_count": local_count,
            },
            "provider": None,  # Would be populated from provider API
            "discrepancy": None,
        }