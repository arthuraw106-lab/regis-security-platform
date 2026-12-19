"""Task Run Scheduler for REGIS orchestration.

Implements a lease-based scheduler with:
- Fair scheduling across projects
- Concurrency caps per project/task
- Budget-aware scheduling
- Lease renewal for long-running tasks
- Priority queue for task runs
"""
from __future__ import annotations

import asyncio
import heapq
import logging
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import IntEnum
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from regis.db import ProjectBudget
from regis.db.models import (
    AttemptStatus,
    NodeStatus,
    PlanNode,
    Task,
    TaskRun,
    TaskRunStatus,
)
from regis.db.session import session_scope
from regis.services.usage import UsageTracker

logger = logging.getLogger(__name__)


class SchedulerPriority(IntEnum):
    """Task run priority levels (lower = higher priority)."""
    CRITICAL = 0
    HIGH = 10
    NORMAL = 50
    LOW = 100
    BACKGROUND = 200


@dataclass(order=True)
class ScheduledTaskRun:
    """Task run in the scheduling queue."""
    sort_key: tuple[int, float] = field(init=False, compare=True)
    priority: SchedulerPriority
    enqueued_at: float
    task_run_id: str = field(compare=False)
    project_id: str = field(compare=False)
    task_id: str = field(compare=False)
    idempotency_key: str | None = field(default=None, compare=False)

    def __post_init__(self):
        self.sort_key = (self.priority.value, self.enqueued_at)


@dataclass
class SchedulerConfig:
    """Scheduler configuration."""
    # Concurrency limits
    max_concurrent_runs_per_project: int = 10
    max_concurrent_runs_global: int = 100
    max_concurrent_nodes_per_run: int = 5

    # Lease settings
    lease_duration_seconds: int = 300  # 5 minutes
    lease_renewal_interval_seconds: int = 60  # 1 minute
    max_lease_renewals: int = 10

    # Fair scheduling
    fair_scheduling_enabled: bool = True
    project_quantum: int = 2  # runs per project per cycle

    # Budget awareness
    budget_check_enabled: bool = True
    budget_warning_threshold: float = 0.8

    # Polling
    poll_interval_seconds: float = 2.0
    batch_size: int = 50

    # Retry
    max_scheduling_retries: int = 3
    retry_delay_seconds: float = 5.0


@dataclass
class ProjectSchedulingState:
    """Per-project scheduling state for fairness."""
    project_id: str
    runs_in_current_quantum: int = 0
    last_scheduled_at: float = 0
    active_leases: dict[str, asyncio.Task] = field(default_factory=dict)


class Scheduler:
    """Lease-based task run scheduler with fair queuing."""

    def __init__(self, config: SchedulerConfig | None = None):
        self.config = config or SchedulerConfig()
        self._queue: list[ScheduledTaskRun] = []
        self._running: dict[str, asyncio.Task] = {}  # task_run_id -> lease task
        self._project_states: dict[str, ProjectSchedulingState] = {}
        self._running_count = 0
        self._shutdown = False
        self._scheduler_task: asyncio.Task | None = None
        self._lease_renewal_tasks: dict[str, asyncio.Task] = {}

    async def start(self) -> None:
        """Start the scheduler background task."""
        if self._scheduler_task is not None:
            return
        self._shutdown = False
        self._scheduler_task = asyncio.create_task(self._scheduler_loop())
        logger.info("Scheduler started")

    async def stop(self, wait: bool = True) -> None:
        """Stop the scheduler."""
        self._shutdown = True
        if self._scheduler_task:
            self._scheduler_task.cancel()
            if wait:
                try:
                    await self._scheduler_task
                except asyncio.CancelledError:
                    pass
        # Cancel all lease renewal tasks
        for task in self._lease_renewal_tasks.values():
            task.cancel()
        await asyncio.gather(*self._lease_renewal_tasks.values(), return_exceptions=True)
        self._lease_renewal_tasks.clear()
        logger.info("Scheduler stopped")

    def enqueue(
        self,
        task_run_id: str,
        project_id: str,
        task_id: str,
        priority: SchedulerPriority = SchedulerPriority.NORMAL,
        idempotency_key: str | None = None,
    ) -> None:
        """Add a task run to the scheduling queue."""
        entry = ScheduledTaskRun(
            priority=priority,
            enqueued_at=time.time(),
            task_run_id=task_run_id,
            project_id=project_id,
            task_id=task_id,
            idempotency_key=idempotency_key,
        )
        heapq.heappush(self._queue, entry)
        logger.debug(f"Enqueued task run {task_run_id} (priority={priority.name})")

    def remove(self, task_run_id: str) -> bool:
        """Remove a task run from the scheduling queue."""
        # Mark as removed by setting a flag; we'll filter when popping
        # Since heap doesn't support efficient removal, we track removed IDs
        if not hasattr(self, '_removed_task_runs'):
            self._removed_task_runs = set()
        self._removed_task_runs.add(task_run_id)
        logger.debug(f"Marked task run {task_run_id} for removal from queue")
        return True

    def _get_project_state(self, project_id: str) -> ProjectSchedulingState:
        if project_id not in self._project_states:
            self._project_states[project_id] = ProjectSchedulingState(project_id=project_id)
        return self._project_states[project_id]

    def _can_schedule_project(self, project_id: str) -> bool:
        """Check if project can be scheduled (fair queuing + caps)."""
        state = self._get_project_state(project_id)

        # Check project concurrency cap
        active_count = len(state.active_leases)
        if active_count >= self.config.max_concurrent_runs_per_project:
            return False

        # Check global cap
        if self._running_count >= self.config.max_concurrent_runs_global:
            return False

        # Fair scheduling: limit quantum per project
        if self.config.fair_scheduling_enabled:
            if state.runs_in_current_quantum >= self.config.project_quantum:
                # Reset quantum if enough time passed
                if time.time() - state.last_scheduled_at > 10.0:
                    state.runs_in_current_quantum = 0
                else:
                    return False

        return True

    async def _scheduler_loop(self) -> None:
        """Main scheduler loop."""
        while not self._shutdown:
            try:
                await self._schedule_batch()
            except Exception as e:
                logger.error(f"Scheduler loop error: {e}", exc_info=True)
            await asyncio.sleep(self.config.poll_interval_seconds)

    async def _schedule_batch(self) -> None:
        """Schedule up to batch_size task runs."""
        scheduled = 0
        requeue: list[ScheduledTaskRun] = []

        # Initialize removed set if not exists
        if not hasattr(self, '_removed_task_runs'):
            self._removed_task_runs = set()

        while scheduled < self.config.batch_size and self._queue:
            entry = heapq.heappop(self._queue)

            # Skip removed task runs
            if entry.task_run_id in self._removed_task_runs:
                self._removed_task_runs.discard(entry.task_run_id)
                logger.debug(f"Skipped removed task run {entry.task_run_id}")
                continue

            # Check if we can schedule this project
            if not self._can_schedule_project(entry.project_id):
                requeue.append(entry)
                continue

            # Check budget if enabled
            if self.config.budget_check_enabled:
                budget_ok = await self._check_budget(entry.project_id)
                if not budget_ok:
                    # Requeue with delay
                    await asyncio.sleep(self.config.retry_delay_seconds)
                    heapq.heappush(self._queue, entry)
                    continue

            # Try to start the task run
            started = await self._start_task_run(entry)
            if started:
                scheduled += 1
                state = self._get_project_state(entry.project_id)
                state.runs_in_current_quantum += 1
                state.last_scheduled_at = time.time()
            else:
                # Failed to start, requeue with retry logic
                requeue.append(entry)

        # Requeue deferred entries
        for entry in requeue:
            heapq.heappush(self._queue, entry)

    async def _check_budget(self, project_id: str) -> bool:
        """Check if project has budget for a new run."""
        try:
            from uuid import UUID
            from sqlalchemy import select

            async with session_scope() as session:
                result = await session.execute(
                    select(ProjectBudget).where(ProjectBudget.project_id == project_id)
                )
                budget = result.scalar_one_or_none()
                if not budget:
                    return True  # No budget set = unlimited

                # Check total budget
                if budget.total_budget_usd is not None and budget.current_month_spent_usd >= budget.total_budget_usd:
                    logger.warning(f"Total budget exceeded for project {project_id}")
                    return False

                # Check monthly budget
                if budget.monthly_budget_usd is not None and budget.current_month_spent_usd >= budget.monthly_budget_usd:
                    logger.warning(f"Monthly budget exceeded for project {project_id}")
                    return False

                # Check daily budget
                if budget.daily_budget_usd is not None and budget.current_day_spent_usd >= budget.daily_budget_usd:
                    logger.warning(f"Daily budget exceeded for project {project_id}")
                    return False

                return True
        except Exception as e:
            logger.error(f"Budget check failed for project {project_id}: {e}")
            return True  # Allow on error (fail-open)

    async def _start_task_run(self, entry: ScheduledTaskRun) -> bool:
        """Start a task run by creating a lease and launching execution."""
        try:
            async with session_scope() as session:
                # Verify task run is still pending/queued
                result = await session.execute(
                    select(TaskRun).where(TaskRun.id == entry.task_run_id)
                )
                task_run = result.scalar_one_or_none()
                if not task_run:
                    return False
                if task_run.status not in (TaskRunStatus.PENDING, TaskRunStatus.QUEUED):
                    return False

                # Mark as RUNNING and create lease
                task_run.status = TaskRunStatus.RUNNING
                task_run.started_at = datetime.now(UTC)
                lease_expires = datetime.now(UTC).timestamp() + self.config.lease_duration_seconds
                metadata = dict(task_run.run_metadata) if task_run.run_metadata else {}
                metadata["lease_expires_at"] = lease_expires
                metadata["scheduler_lease_id"] = entry.task_run_id
                task_run.run_metadata = metadata
                await session.commit()

            # Start lease renewal task
            lease_task = asyncio.create_task(self._lease_renewal_loop(entry.task_run_id))
            self._lease_renewal_tasks[entry.task_run_id] = lease_task

            # Start execution task
            exec_task = asyncio.create_task(self._execute_task_run(entry.task_run_id))
            self._running[entry.task_run_id] = exec_task
            self._running_count += 1

            state = self._get_project_state(entry.project_id)
            state.active_leases[entry.task_run_id] = exec_task

            logger.info(f"Started task run {entry.task_run_id} (project={entry.project_id})")
            return True

        except Exception as e:
            logger.error(f"Failed to start task run {entry.task_run_id}: {e}", exc_info=True)
            return False

    async def _lease_renewal_loop(self, task_run_id: str) -> None:
        """Periodically renew the lease for a running task run."""
        renewals = 0
        while renewals < self.config.max_lease_renewals:
            await asyncio.sleep(self.config.lease_renewal_interval_seconds)
            try:
                async with session_scope() as session:
                    result = await session.execute(
                        select(TaskRun).where(TaskRun.id == task_run_id)
                    )
                    task_run = result.scalar_one_or_none()
                    if not task_run or task_run.status != TaskRunStatus.RUNNING:
                        break

                    lease_expires = datetime.now(UTC).timestamp() + self.config.lease_duration_seconds
                    task_run.metadata = task_run.metadata or {}
                    task_run.metadata["lease_expires_at"] = lease_expires
                    await session.commit()
                    renewals += 1
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Lease renewal failed for {task_run_id}: {e}")

        # Lease expired - task run will be picked up by reaper
        logger.warning(f"Lease expired for task run {task_run_id} after {renewals} renewals")

    async def _execute_task_run(self, task_run_id: str) -> None:
        """Execute a task run through its node graph using the execution engine."""
        from regis.services.execution import execute_task_run

        try:
            # Get project_id for the task run
            async with session_scope() as session:
                result = await session.execute(
                    select(TaskRun).where(TaskRun.id == task_run_id)
                )
                task_run = result.scalar_one_or_none()
                if not task_run:
                    raise ValueError(f"Task run not found: {task_run_id}")
                project_id = str(task_run.project_id)

            # Execute using the execution engine
            result = await execute_task_run(task_run_id, project_id)

            if not result.get("success", False):
                error = result.get("error", "Unknown error")
                raise RuntimeError(f"Task run failed: {error}")

            logger.info(f"Task run {task_run_id} completed successfully")

        except asyncio.CancelledError:
            logger.info(f"Task run {task_run_id} cancelled")
            async with session_scope() as session:
                result = await session.execute(
                    select(TaskRun).where(TaskRun.id == task_run_id)
                )
                task_run = result.scalar_one_or_none()
                if task_run:
                    task_run.status = TaskRunStatus.CANCELLED
                    task_run.completed_at = datetime.now(UTC)
                    await session.commit()
        except Exception as e:
            logger.error(f"Task run {task_run_id} failed: {e}", exc_info=True)
            async with session_scope() as session:
                result = await session.execute(
                    select(TaskRun).where(TaskRun.id == task_run_id)
                )
                task_run = result.scalar_one_or_none()
                if task_run:
                    task_run.status = TaskRunStatus.FAILED
                    task_run.error = str(e)
                    task_run.completed_at = datetime.now(UTC)
                    await session.commit()
        finally:
            self._cleanup_task_run(task_run_id)

    def _cleanup_task_run(self, task_run_id: str) -> None:
        """Clean up scheduler state for a completed task run."""
        self._running.pop(task_run_id, None)
        self._running_count = max(0, self._running_count - 1)
        lease_task = self._lease_renewal_tasks.pop(task_run_id, None)
        if lease_task:
            lease_task.cancel()

        # Remove from project state
        for state in self._project_states.values():
            state.active_leases.pop(task_run_id, None)


# Global scheduler instance
_scheduler: Scheduler | None = None


def get_scheduler() -> Scheduler:
    """Get the global scheduler instance."""
    global _scheduler
    if _scheduler is None:
        _scheduler = Scheduler()
    return _scheduler


async def start_scheduler(config: SchedulerConfig | None = None) -> Scheduler:
    """Start the global scheduler."""
    global _scheduler
    _scheduler = Scheduler(config)
    await _scheduler.start()
    return _scheduler


async def stop_scheduler() -> None:
    """Stop the global scheduler."""
    global _scheduler
    if _scheduler:
        await _scheduler.stop()
        _scheduler = None