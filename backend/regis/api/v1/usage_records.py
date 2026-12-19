"""Usage Records API endpoints (P2-6)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from regis.api.deps import get_db, get_project_id_from_api_key
from regis.core.ids import UUIDv7
from regis.db.models import UsageRecord
from regis.services.usage_records import UsageRecordService

router = APIRouter(prefix="/usage", tags=["Usage Records"])


# ============================================================================
# Request/Response Models
# ============================================================================


class UsageRecordResponse(BaseModel):
    """Usage record response."""

    id: str
    project_id: str
    task_run_id: str | None = None
    attempt_id: str | None = None
    provider_id: str
    model_id: str
    request_type: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    prompt_cost_usd: float
    completion_cost_usd: float
    total_cost_usd: float
    input_price_per_1m_usd: float
    output_price_per_1m_usd: float
    latency_ms: int
    status: str
    error_message: str | None = None
    refusal_reason: str | None = None
    refusal_details: dict | None = None
    request_metadata: dict
    response_metadata: dict
    idempotency_key: str | None = None
    occurred_at: datetime
    created_at: datetime

    @classmethod
    def from_model(cls, record: UsageRecord) -> "UsageRecordResponse":
        return cls(
            id=str(record.id),
            project_id=str(record.project_id),
            task_run_id=str(record.task_run_id) if record.task_run_id else None,
            attempt_id=str(record.attempt_id) if record.attempt_id else None,
            provider_id=record.provider_id,
            model_id=record.model_id,
            request_type=record.request_type,
            prompt_tokens=record.prompt_tokens,
            completion_tokens=record.completion_tokens,
            total_tokens=record.total_tokens,
            prompt_cost_usd=float(record.prompt_cost_usd),
            completion_cost_usd=float(record.completion_cost_usd),
            total_cost_usd=float(record.total_cost_usd),
            input_price_per_1m_usd=float(record.input_price_per_1m_usd),
            output_price_per_1m_usd=float(record.output_price_per_1m_usd),
            latency_ms=record.latency_ms,
            status=record.status,
            error_message=record.error_message,
            refusal_reason=record.refusal_reason,
            refusal_details=record.refusal_details,
            request_metadata=record.request_metadata,
            response_metadata=record.response_metadata,
            idempotency_key=record.idempotency_key,
            occurred_at=record.occurred_at,
            created_at=record.created_at,
        )


class UsageSummaryResponse(BaseModel):
    """Usage summary response."""

    project_id: str
    period: dict[str, str | None]
    summary: dict[str, float | int]
    by_model: list[dict[str, float | int | str]]
    by_provider: list[dict[str, float | int | str]]
    by_status: dict[str, int]


class ReconciliationResponse(BaseModel):
    """Provider reconciliation response."""

    project_id: str
    provider_id: str
    period: dict[str, str]
    local: dict[str, float | int]
    provider: dict | None
    discrepancy: dict | None


class ListUsageRecordsParams(BaseModel):
    """Query parameters for listing usage records."""

    start_date: datetime | None = Query(None, description="Filter by start date (ISO 8601)")
    end_date: datetime | None = Query(None, description="Filter by end date (ISO 8601)")
    provider_id: str | None = Query(None, description="Filter by provider ID")
    model_id: str | None = Query(None, description="Filter by model ID")
    status: str | None = Query(None, description="Filter by status")
    limit: int = Query(100, ge=1, le=1000, description="Max records to return")
    offset: int = Query(0, ge=0, description="Offset for pagination")


# ============================================================================
# Endpoints
# ============================================================================


@router.get(
    "/summary",
    response_model=UsageSummaryResponse,
    summary="Get usage summary for project",
    description="Returns aggregated usage statistics including costs, tokens, and breakdowns by model/provider/status.",
)
async def get_usage_summary(
    project_id: Annotated[str, Depends(get_project_id_from_api_key)],
    start_date: datetime | None = Query(None, description="Filter by start date (ISO 8601)"),
    end_date: datetime | None = Query(None, description="Filter by end date (ISO 8601)"),
    provider_id: str | None = Query(None, description="Filter by provider ID"),
    model_id: str | None = Query(None, description="Filter by model ID"),
    session: AsyncSession = Depends(get_db),
) -> UsageSummaryResponse:
    """Get usage summary for the current project."""
    service = UsageRecordService(session)
    summary = await service.get_usage_summary(
        project_id=project_id,
        start_date=start_date,
        end_date=end_date,
        provider_id=provider_id,
        model_id=model_id,
    )
    return UsageSummaryResponse(**summary)


@router.get(
    "/records",
    response_model=list[UsageRecordResponse],
    summary="List usage records",
    description="Returns paginated usage records with optional filters.",
)
async def list_usage_records(
    project_id: Annotated[str, Depends(get_project_id_from_api_key)],
    params: Annotated[ListUsageRecordsParams, Depends()],
    session: AsyncSession = Depends(get_db),
) -> list[UsageRecordResponse]:
    """List usage records for the current project."""
    service = UsageRecordService(session)
    records = await service.list_usage_records(
        project_id=project_id,
        start_date=params.start_date,
        end_date=params.end_date,
        provider_id=params.provider_id,
        model_id=params.model_id,
        status=params.status,
        limit=params.limit,
        offset=params.offset,
    )
    return [UsageRecordResponse.from_model(r) for r in records]


@router.get(
    "/reconcile/{provider_id}",
    response_model=ReconciliationResponse,
    summary="Reconcile usage with provider billing",
    description="Compares local usage records with provider billing data (placeholder for provider API integration).",
)
async def reconcile_usage(
    provider_id: str,
    project_id: Annotated[str, Depends(get_project_id_from_api_key)],
    start_date: datetime = Query(..., description="Reconciliation period start (ISO 8601)"),
    end_date: datetime = Query(..., description="Reconciliation period end (ISO 8601)"),
    session: AsyncSession = Depends(get_db),
) -> ReconciliationResponse:
    """Reconcile usage records with provider billing."""
    service = UsageRecordService(session)
    reconciliation = await service.reconcile_with_provider(
        project_id=project_id,
        provider_id=provider_id,
        start_date=start_date,
        end_date=end_date,
    )
    return ReconciliationResponse(**reconciliation)


@router.get(
    "/records/{record_id}",
    response_model=UsageRecordResponse,
    summary="Get a single usage record",
    description="Returns a specific usage record by ID.",
)
async def get_usage_record(
    record_id: str,
    project_id: Annotated[str, Depends(get_project_id_from_api_key)],
    session: AsyncSession = Depends(get_db),
) -> UsageRecordResponse:
    """Get a single usage record."""
    result = await session.execute(
        select(UsageRecord).where(
            UsageRecord.id == record_id,
            UsageRecord.project_id == project_id,
        )
    )
    record = result.scalar_one_or_none()
    if not record:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="Usage record not found")
    return UsageRecordResponse.from_model(record)