"""Audit log endpoints."""

from __future__ import annotations
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from regis.api.deps import CurrentUser, get_db, verify_project_access
from regis.api.schemas import AuditLogRead, PaginatedResponse
from regis.core.pagination import paginate
from regis.db.models import AuditLog

router = APIRouter()


@router.get("", response_model=PaginatedResponse[AuditLogRead])
async def list_audit_logs(
    project_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: CurrentUser,
    page: int = 1,
    page_size: int = 50,
    action: str | None = None,
) -> PaginatedResponse[AuditLogRead]:
    """List audit logs for a project."""
    await verify_project_access(project_id, current_user, db)

    query = select(AuditLog).where(AuditLog.project_id == project_id)
    if action:
        query = query.where(AuditLog.action == action)
    query = query.order_by(AuditLog.created_at.desc())

    return await paginate(db, query, page, page_size, AuditLogRead)


@router.get("/{log_id}", response_model=AuditLogRead)
async def get_audit_log(
    project_id: str,
    log_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: CurrentUser,
) -> AuditLogRead:
    """Get audit log by ID."""
    await verify_project_access(project_id, current_user, db)

    result = await db.execute(
        select(AuditLog).where(AuditLog.id == log_id, AuditLog.project_id == project_id)
    )
    log = result.scalar_one_or_none()
    if not log:
        raise HTTPException(status_code=404, detail="Audit log not found")

    return AuditLogRead.model_validate(log)