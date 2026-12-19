"""Audit log service for recording system events."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from regis.db.models import AuditLog
from regis.db.session import UnitOfWork


class AuditLogService:
    """Service for creating and managing audit log entries."""

    def __init__(self, uow: UnitOfWork):
        self.uow = uow

    async def log_event(
        self,
        *,
        action: str,
        project_id: UUID | str | None = None,
        user_id: UUID | str | None = None,
        resource_type: str | None = None,
        resource_id: str | None = None,
        details: dict[str, Any] | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> AuditLog:
        """Create an audit log entry."""
        log = AuditLog(
            project_id=project_id,
            user_id=user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details=details or {},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        self.uow.session.add(log)
        await self.uow.flush()
        return log


async def create_audit_log(
    uow: UnitOfWork,
    *,
    action: str,
    project_id: UUID | str | None = None,
    user_id: UUID | str | None = None,
    resource_type: str | None = None,
    resource_id: str | None = None,
    details: dict[str, Any] | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> AuditLog:
    """Convenience function to create an audit log entry."""
    service = AuditLogService(uow)
    return await service.log_event(
        action=action,
        project_id=project_id,
        user_id=user_id,
        resource_type=resource_type,
        resource_id=resource_id,
        details=details,
        ip_address=ip_address,
        user_agent=user_agent,
    )