"""Usage and budget API endpoints."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from regis.api.deps import CurrentUser, get_db, verify_project_access
from regis.api.schemas import (
    ProjectBudgetRead,
    ProjectBudgetUpdate,
    UsageByModel,
    UsageByProvider,
    UsageSummary,
)
from regis.db import ProjectBudget
from regis.db.models import Project
from regis.db.session import UnitOfWork
from regis.services import UsageTracker

router = APIRouter(prefix="/projects", tags=["usage"])


@router.get("/{project_id}/usage/summary", response_model=UsageSummary)
async def get_usage_summary(
    project_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: CurrentUser,
    start_date: datetime | None = Query(None, description="Start date for usage period (ISO format)"),
    end_date: datetime | None = Query(None, description="End date for usage period (ISO format)"),
) -> UsageSummary:
    """Get usage summary for a project."""
    await verify_project_access(project_id, current_user, db)

    async with UnitOfWork() as uow:
        tracker = UsageTracker(uow)
        summary = await tracker.get_usage_summary(
            project_id=UUID(project_id),
            start_date=start_date,
            end_date=end_date,
        )

    return UsageSummary(
        project_id=summary["project_id"],
        period=summary["period"],
        summary=summary["summary"],
        by_model=[UsageByModel(**item) for item in summary["by_model"]],
        by_provider=[UsageByProvider(**item) for item in summary["by_provider"]],
    )


@router.get("/{project_id}/usage/budget", response_model=ProjectBudgetRead)
async def get_project_budget(
    project_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: CurrentUser,
) -> ProjectBudgetRead:
    """Get project budget information."""
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(select(ProjectBudget).where(ProjectBudget.project_id == project_id))
    budget = result.scalar_one_or_none()

    if not budget:
        # Return default budget info
        return ProjectBudgetRead(
            project_id=project_id,
            current_month_spent_usd=0.0,
            current_day_spent_usd=0.0,
        )

    # Check if budget is exceeded
    is_exceeded = False
    exceeded_message = None
    if budget.total_budget_usd and budget.current_month_spent_usd >= budget.total_budget_usd:
        is_exceeded = True
        exceeded_message = f"Total budget exceeded: ${budget.current_month_spent_usd} / ${budget.total_budget_usd}"
    elif budget.monthly_budget_usd and budget.current_month_spent_usd >= budget.monthly_budget_usd:
        is_exceeded = True
        exceeded_message = f"Monthly budget exceeded: ${budget.current_month_spent_usd} / ${budget.monthly_budget_usd}"
    elif budget.daily_budget_usd and budget.current_day_spent_usd >= budget.daily_budget_usd:
        is_exceeded = True
        exceeded_message = f"Daily budget exceeded: ${budget.current_day_spent_usd} / ${budget.daily_budget_usd}"

    return ProjectBudgetRead(
        project_id=project_id,
        total_budget_usd=float(budget.total_budget_usd) if budget.total_budget_usd else None,
        monthly_budget_usd=float(budget.monthly_budget_usd) if budget.monthly_budget_usd else None,
        daily_budget_usd=float(budget.daily_budget_usd) if budget.daily_budget_usd else None,
        alert_threshold_pct=float(budget.alert_threshold_pct),
        alert_webhook_url=budget.alert_webhook_url,
        current_month_spent_usd=float(budget.current_month_spent_usd),
        current_day_spent_usd=float(budget.current_day_spent_usd),
        last_month_reset=budget.last_month_reset,
        last_day_reset=budget.last_day_reset,
        is_exceeded=is_exceeded,
        exceeded_message=exceeded_message,
    )


@router.patch("/{project_id}/usage/budget", response_model=ProjectBudgetRead)
async def update_project_budget(
    project_id: str,
    budget_data: ProjectBudgetUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: CurrentUser,
) -> ProjectBudgetRead:
    """Update project budget limits (owner only)."""
    await verify_project_access(project_id, current_user, db)

    # Only owner can update budget
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    if project.owner_id != str(current_user.id):
        raise HTTPException(status_code=403, detail="Only project owner can update budget")

    # Get or create budget
    result = await db.execute(select(ProjectBudget).where(ProjectBudget.project_id == project_id))
    budget = result.scalar_one_or_none()

    if not budget:
        from regis.core.ids import new_id
        from uuid import UUID
        budget = ProjectBudget(id=new_id(), project_id=UUID(project_id))
        db.add(budget)

    update_data = budget_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        if value is not None:
            setattr(budget, field, value)

    await db.commit()
    await db.refresh(budget)

    # Check if budget is exceeded
    is_exceeded = False
    exceeded_message = None
    if budget.total_budget_usd and budget.current_month_spent_usd >= budget.total_budget_usd:
        is_exceeded = True
        exceeded_message = f"Total budget exceeded: ${budget.current_month_spent_usd} / ${budget.total_budget_usd}"
    elif budget.monthly_budget_usd and budget.current_month_spent_usd >= budget.monthly_budget_usd:
        is_exceeded = True
        exceeded_message = f"Monthly budget exceeded: ${budget.current_month_spent_usd} / ${budget.monthly_budget_usd}"
    elif budget.daily_budget_usd and budget.current_day_spent_usd >= budget.daily_budget_usd:
        is_exceeded = True
        exceeded_message = f"Daily budget exceeded: ${budget.current_day_spent_usd} / ${budget.daily_budget_usd}"

    return ProjectBudgetRead(
        project_id=project_id,
        total_budget_usd=float(budget.total_budget_usd) if budget.total_budget_usd else None,
        monthly_budget_usd=float(budget.monthly_budget_usd) if budget.monthly_budget_usd else None,
        daily_budget_usd=float(budget.daily_budget_usd) if budget.daily_budget_usd else None,
        alert_threshold_pct=float(budget.alert_threshold_pct),
        alert_webhook_url=budget.alert_webhook_url,
        current_month_spent_usd=float(budget.current_month_spent_usd),
        current_day_spent_usd=float(budget.current_day_spent_usd),
        last_month_reset=budget.last_month_reset,
        last_day_reset=budget.last_day_reset,
        is_exceeded=is_exceeded,
        exceeded_message=exceeded_message,
    )
