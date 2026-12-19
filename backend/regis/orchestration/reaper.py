"""Task Run Reaper for REGIS orchestration.

Detects and recovers stale/abandoned task runs:
- Expired leases (scheduler crashed or task run stuck)
- Orphaned runs (no heartbeat)
- Stuck nodes (running too long)
- Automatic retry with backoff
"""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from regis.db.models import (
    NodeStatus,
    PlanNode,
    TaskRun,
    TaskRunStatus,
)
from regis.db.session import session_scope

logger = logging.getLogger(__name__)


@dataclass
class ReaperConfig:
    """Reaper configuration."""
    # Lease expiration
    lease_grace_period_seconds: int = 60  # extra time after lease expires

    # Stuck detection
    node_stuck_timeout_seconds: int = 600  # 10 minutes
    run_stuck_timeout_seconds: int = 3600  # 1 hour

    # Recovery
    max_recovery_retries: int = 3
    recovery_backoff_base_seconds: int = 30
    recovery_backoff_max_seconds: int = 300

    # Polling
    poll_interval_seconds: int = 30
    batch_size: int = 100


@dataclass
class RecoveryAction:
    """Action taken by reaper."""
    task_run_id: str
    action: str  # "retry", "fail", "cancel"
    reason: str
    attempt: int


class Reaper:
    """Detects and recovers stale task runs."""

    def __init__(self, config: ReaperConfig | None = None):
        self.config = config or ReaperConfig()
        self._running = False
        self._reaper_task: asyncio.Task | None = None
        self._recovery_counts: dict[str, int] = {}

    async def start(self) -> None:
        """Start the reaper background task."""
        if self._reaper_task is not None:
            return
        self._running = True
        self._reaper_task = asyncio.create_task(self._reaper_loop())
        logger.info("Reaper started")

    async def stop(self, wait: bool = True) -> None:
        """Stop the reaper."""
        self._running = False
        if self._reaper_task:
            self._reaper_task.cancel()
            if wait:
                try:
                    await self._reaper_task
                except asyncio.CancelledError:
                    pass
        logger.info("Reaper stopped")

    async def _reaper_loop(self) -> None:
        """Main reaper loop."""
        while self._running:
            try:
                await self._scan_and_recover()
            except Exception as e:
                logger.error(f"Reaper loop error: {e}", exc_info=True)
            await asyncio.sleep(self.config.poll_interval_seconds)

    async def _scan_and_recover(self) -> None:
        """Scan for stale runs and recover them."""
        now = datetime.now(UTC)
        actions: list[RecoveryAction] = []

        async with session_scope() as session:
            # 1. Find runs with expired leases
            expired_runs = await self._find_expired_leases(session, now)
            for run in expired_runs:
                action = await self._recover_expired_lease(session, run, now)
                if action:
                    actions.append(action)

            # 2. Find stuck nodes
            stuck_nodes = await self._find_stuck_nodes(session, now)
            for node in stuck_nodes:
                action = await self._recover_stuck_node(session, node, now)
                if action:
                    actions.append(action)

            # 3. Find stuck runs (no progress for too long)
            stuck_runs = await self._find_stuck_runs(session, now)
            for run in stuck_runs:
                action = await self._recover_stuck_run(session, run, now)
                if action:
                    actions.append(action)

        # Log recovery actions
        for action in actions:
            logger.warning(
                f"Reaper action: {action.action} for task_run {action.task_run_id} "
                f"(attempt {action.attempt}): {action.reason}"
            )

    async def _find_expired_leases(self, session: AsyncSession, now: datetime) -> list[TaskRun]:
        """Find task runs with expired leases."""
        result = await session.execute(
            select(TaskRun).where(
                TaskRun.status == TaskRunStatus.RUNNING,
                TaskRun.context.isnot(None),
            )
        )
        runs = list(result.scalars().all())

        expired = []
        for run in runs:
            lease_expires = run.context.get("lease_expires_at") if run.context else None
            if lease_expires:
                lease_expires_dt = datetime.fromtimestamp(lease_expires, tz=UTC)
                if lease_expires_dt + self._grace_delta() < now:
                    expired.append(run)

        return expired

    def _grace_delta(self):
        from datetime import timedelta
        return timedelta(seconds=self.config.lease_grace_period_seconds)

    async def _recover_expired_lease(
        self, session: AsyncSession, run: TaskRun, now: datetime
    ) -> RecoveryAction | None:
        """Recover a task run with expired lease."""
        task_run_id = str(run.id)
        attempt = self._recovery_counts.get(task_run_id, 0) + 1

        if attempt > self.config.max_recovery_retries:
            # Max retries exceeded - fail the run
            await session.execute(
                update(TaskRun)
                .where(TaskRun.id == run.id)
                .values(
                    status=TaskRunStatus.FAILED,
                    error=f"Lease expired after {self.config.max_recovery_retries} recovery attempts",
                    completed_at=now,
                )
            )
            await session.commit()
            self._recovery_counts.pop(task_run_id, None)
            return RecoveryAction(
                task_run_id=task_run_id,
                action="fail",
                reason=f"Max recovery retries ({self.config.max_recovery_retries}) exceeded",
                attempt=attempt,
            )

        # Reset to PENDING for scheduler to pick up
        await session.execute(
            update(TaskRun)
            .where(TaskRun.id == run.id)
            .values(
                status=TaskRunStatus.PENDING,
                error=None,
                context={
                    **(run.context or {}),
                    "recovery_attempt": attempt,
                    "last_recovery_at": now.isoformat(),
                },
            )
        )
        await session.commit()

        self._recovery_counts[task_run_id] = attempt

        return RecoveryAction(
            task_run_id=task_run_id,
            action="retry",
            reason="Lease expired, reset to PENDING for reschedule",
            attempt=attempt,
        )

    async def _find_stuck_nodes(self, session: AsyncSession, now: datetime) -> list[PlanNode]:
        """Find nodes that have been RUNNING too long."""
        from datetime import timedelta
        cutoff = now - timedelta(seconds=self.config.node_stuck_timeout_seconds)

        result = await session.execute(
            select(PlanNode).where(
                PlanNode.status == NodeStatus.RUNNING,
                PlanNode.started_at.isnot(None),
                PlanNode.started_at < cutoff,
            )
        )
        return list(result.scalars().all())

    async def _recover_stuck_node(
        self, session: AsyncSession, node: PlanNode, now: datetime
    ) -> RecoveryAction | None:
        """Mark a stuck node as FAILED."""
        task_run_id = str(node.task_run_id) if hasattr(node, 'task_run_id') else "unknown"

        await session.execute(
            update(PlanNode)
            .where(PlanNode.id == node.id)
            .values(
                status=NodeStatus.FAILED,
                error=f"Node stuck (exceeded {self.config.node_stuck_timeout_seconds}s timeout)",
                completed_at=now,
            )
        )
        await session.commit()

        return RecoveryAction(
            task_run_id=task_run_id,
            action="fail",
            reason=f"Node {node.id} stuck, marked FAILED",
            attempt=0,
        )

    async def _find_stuck_runs(self, session: AsyncSession, now: datetime) -> list[TaskRun]:
        """Find runs that haven't made progress for too long."""
        from datetime import timedelta
        cutoff = now - timedelta(seconds=self.config.run_stuck_timeout_seconds)

        result = await session.execute(
            select(TaskRun).where(
                TaskRun.status == TaskRunStatus.RUNNING,
                TaskRun.updated_at < cutoff,
            )
        )
        return list(result.scalars().all())

    async def _recover_stuck_run(
        self, session: AsyncSession, run: TaskRun, now: datetime
    ) -> RecoveryAction | None:
        """Recover a stuck run by resetting to PENDING."""
        task_run_id = str(run.id)
        attempt = self._recovery_counts.get(task_run_id, 0) + 1

        if attempt > self.config.max_recovery_retries:
            await session.execute(
                update(TaskRun)
                .where(TaskRun.id == run.id)
                .values(
                    status=TaskRunStatus.FAILED,
                    error=f"Run stuck after {self.config.max_recovery_retries} recovery attempts",
                    completed_at=now,
                )
            )
            await session.commit()
            self._recovery_counts.pop(task_run_id, None)
            return RecoveryAction(
                task_run_id=task_run_id,
                action="fail",
                reason=f"Max recovery retries exceeded for stuck run",
                attempt=attempt,
            )

        await session.execute(
            update(TaskRun)
            .where(TaskRun.id == run.id)
            .values(
                status=TaskRunStatus.PENDING,
                error=None,
                context={
                    **(run.context or {}),
                    "recovery_attempt": attempt,
                    "last_recovery_at": now.isoformat(),
                    "stuck_recovery": True,
                },
            )
        )
        await session.commit()

        self._recovery_counts[task_run_id] = attempt

        return RecoveryAction(
            task_run_id=task_run_id,
            action="retry",
            reason="Run stuck, reset to PENDING for reschedule",
            attempt=attempt,
        )


# Global reaper instance
_reaper: Reaper | None = None


def get_reaper() -> Reaper:
    """Get the global reaper instance."""
    global _reaper
    if _reaper is None:
        _reaper = Reaper()
    return _reaper


async def start_reaper(config: ReaperConfig | None = None) -> Reaper:
    """Start the global reaper."""
    global _reaper
    _reaper = Reaper(config)
    await _reaper.start()
    return _reaper


async def stop_reaper() -> None:
    """Stop the global reaper."""
    global _reaper
    if _reaper:
        await _reaper.stop()
        _reaper = None