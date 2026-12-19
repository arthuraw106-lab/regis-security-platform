"""Execution Engine for REGIS orchestration.

Handles node execution with:
- Event emission (ExecutionEvent + OutboxEvent)
- Attempt tracking
- Tool invocation tracking
- Refusal handling
- Conflict detection
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from regis.db.models import (
    Attempt,
    AttemptStatus,
    ExecutionEvent,
    EventType,
    NodeStatus,
    OutboxEvent,
    PlanNode,
    TaskRun,
    TaskRunStatus,
    ToolInvocation,
)
from regis.db.session import session_scope
from regis.runtime.node_executors import execute_plan_node, get_node_executor

logger = logging.getLogger(__name__)


@dataclass
class ExecutionResult:
    """Result of node execution."""
    success: bool
    output: dict[str, Any] | None = None
    error: str | None = None
    attempt_id: str | None = None


class EventEmitter:
    """Emits execution events to database and outbox."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self._sequence_cache: dict[str, int] = {}

    async def _next_sequence(self, task_run_id: str) -> int:
        """Get next sequence number for task run."""
        if task_run_id not in self._sequence_cache:
            result = await self.session.execute(
                select(func.coalesce(func.max(ExecutionEvent.sequence), 0)).where(
                    ExecutionEvent.task_run_id == task_run_id
                )
            )
            self._sequence_cache[task_run_id] = result.scalar_one()
        self._sequence_cache[task_run_id] += 1
        return self._sequence_cache[task_run_id]

    def _serialize(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Serialize payload for JSON storage."""
        from regis.api.v1.tasks import _serialize_payload
        return _serialize_payload(payload)

    async def emit(
        self,
        project_id: str,
        task_run_id: str,
        event_type: EventType,
        payload: dict[str, Any],
        node_id: str | None = None,
        attempt_id: str | None = None,
    ) -> ExecutionEvent:
        """Emit an execution event and outbox event."""
        sequence = await self._next_sequence(task_run_id)
        serialized = self._serialize(payload)

        event = ExecutionEvent(
            project_id=project_id,
            task_run_id=task_run_id,
            node_id=node_id,
            attempt_id=attempt_id,
            event_type=event_type,
            payload=serialized,
            sequence=sequence,
        )
        self.session.add(event)

        outbox = OutboxEvent(
            project_id=project_id,
            aggregate_type="task_run",
            aggregate_id=task_run_id,
            event_type=event_type.value,
            payload=serialized,
        )
        self.session.add(outbox)

        logger.debug(f"Emitted event {event_type.value} for run {task_run_id} (seq={sequence})")
        return event

    async def emit_node_started(
        self,
        project_id: str,
        task_run_id: str,
        node: PlanNode,
        attempt_id: str,
    ) -> ExecutionEvent:
        return await self.emit(
            project_id,
            task_run_id,
            EventType.NODE_STARTED,
            {
                "node_id": str(node.id),
                "node_name": node.node_id,
                "node_type": node.node_type,
                "attempt_id": attempt_id,
            },
            node_id=node.id,
            attempt_id=attempt_id,
        )

    async def emit_node_completed(
        self,
        project_id: str,
        task_run_id: str,
        node: PlanNode,
        attempt_id: str,
        output: dict[str, Any],
    ) -> ExecutionEvent:
        return await self.emit(
            project_id,
            task_run_id,
            EventType.NODE_COMPLETED,
            {
                "node_id": str(node.id),
                "node_name": node.node_id,
                "node_type": node.node_type,
                "attempt_id": attempt_id,
                "output": output,
            },
            node_id=node.id,
            attempt_id=attempt_id,
        )

    async def emit_node_failed(
        self,
        project_id: str,
        task_run_id: str,
        node: PlanNode,
        attempt_id: str,
        error: str,
    ) -> ExecutionEvent:
        return await self.emit(
            project_id,
            task_run_id,
            EventType.NODE_FAILED,
            {
                "node_id": str(node.id),
                "node_name": node.node_id,
                "node_type": node.node_type,
                "attempt_id": attempt_id,
                "error": error,
            },
            node_id=node.id,
            attempt_id=attempt_id,
        )

    async def emit_attempt_started(
        self,
        project_id: str,
        task_run_id: str,
        attempt: Attempt,
    ) -> ExecutionEvent:
        return await self.emit(
            project_id,
            task_run_id,
            EventType.ATTEMPT_STARTED,
            {
                "attempt_id": str(attempt.id),
                "node_id": attempt.node_id,
                "attempt_number": attempt.attempt_number,
                "executor": attempt.executor,
            },
            node_id=attempt.node_id,
            attempt_id=str(attempt.id),
        )

    async def emit_attempt_completed(
        self,
        project_id: str,
        task_run_id: str,
        attempt: Attempt,
    ) -> ExecutionEvent:
        return await self.emit(
            project_id,
            task_run_id,
            EventType.ATTEMPT_COMPLETED,
            {
                "attempt_id": str(attempt.id),
                "node_id": attempt.node_id,
                "attempt_number": attempt.attempt_number,
                "output": attempt.output,
                "duration_ms": attempt.duration_ms,
            },
            node_id=attempt.node_id,
            attempt_id=str(attempt.id),
        )

    async def emit_attempt_failed(
        self,
        project_id: str,
        task_run_id: str,
        attempt: Attempt,
    ) -> ExecutionEvent:
        return await self.emit(
            project_id,
            task_run_id,
            EventType.ATTEMPT_FAILED,
            {
                "attempt_id": str(attempt.id),
                "node_id": attempt.node_id,
                "attempt_number": attempt.attempt_number,
                "error": attempt.error,
                "duration_ms": attempt.duration_ms,
            },
            node_id=attempt.node_id,
            attempt_id=str(attempt.id),
        )

    async def emit_task_run_started(
        self,
        project_id: str,
        task_run_id: str,
    ) -> ExecutionEvent:
        return await self.emit(
            project_id,
            task_run_id,
            EventType.TASK_RUN_STARTED,
            {"task_run_id": task_run_id},
        )

    async def emit_task_run_completed(
        self,
        project_id: str,
        task_run_id: str,
    ) -> ExecutionEvent:
        return await self.emit(
            project_id,
            task_run_id,
            EventType.TASK_RUN_COMPLETED,
            {"task_run_id": task_run_id},
        )

    async def emit_task_run_failed(
        self,
        project_id: str,
        task_run_id: str,
        error: str,
    ) -> ExecutionEvent:
        return await self.emit(
            project_id,
            task_run_id,
            EventType.TASK_RUN_FAILED,
            {"task_run_id": task_run_id, "error": error},
        )


class AttemptTracker:
    """Tracks node execution attempts."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_attempt(
        self,
        project_id: str,
        task_run_id: str,
        node_id: str,
        executor: str = "local",
        input_params: dict[str, Any] | None = None,
    ) -> Attempt:
        """Create a new attempt for a node."""
        # Get next attempt number
        result = await self.session.execute(
            select(func.coalesce(func.max(Attempt.attempt_number), 0)).where(
                Attempt.node_id == node_id
            )
        )
        attempt_number = result.scalar_one() + 1

        attempt = Attempt(
            project_id=project_id,
            task_run_id=task_run_id,
            node_id=node_id,
            attempt_number=attempt_number,
            status=AttemptStatus.RUNNING,
            input_params=input_params or {},
            executor=executor,
            started_at=datetime.now(UTC),
        )
        self.session.add(attempt)
        await self.session.flush()
        return attempt

    async def complete_attempt(
        self,
        attempt: Attempt,
        output: dict[str, Any],
        success: bool = True,
    ) -> None:
        """Mark attempt as completed."""
        attempt.status = AttemptStatus.COMPLETED if success else AttemptStatus.FAILED
        attempt.output = output
        attempt.completed_at = datetime.now(UTC)
        if attempt.started_at:
            delta = attempt.completed_at - attempt.started_at
            attempt.duration_ms = int(delta.total_seconds() * 1000)
        await self.session.flush()

    async def fail_attempt(
        self,
        attempt: Attempt,
        error: str,
    ) -> None:
        """Mark attempt as failed."""
        attempt.status = AttemptStatus.FAILED
        attempt.error = error
        attempt.completed_at = datetime.now(UTC)
        if attempt.started_at:
            delta = attempt.completed_at - attempt.started_at
            attempt.duration_ms = int(delta.total_seconds() * 1000)
        await self.session.flush()


class ToolInvocationTracker:
    """Tracks tool invocations during execution."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def record_invocation(
        self,
        project_id: str,
        attempt_id: str,
        tool_name: str,
        input_params: dict[str, Any],
        output: dict[str, Any] | None = None,
        error: str | None = None,
        duration_ms: int | None = None,
        mcp_token_id: str | None = None,
    ) -> ToolInvocation:
        """Record a tool invocation."""
        invocation = ToolInvocation(
            project_id=project_id,
            attempt_id=attempt_id,
            tool_name=tool_name,
            input_params=input_params,
            output=output,
            error=error,
            duration_ms=duration_ms,
            mcp_token_id=mcp_token_id,
        )
        self.session.add(invocation)
        await self.session.flush()
        return invocation


class RefusalHandler:
    """Handles LLM/tool refusals and conflicts."""

    def __init__(self, session: AsyncSession):
        self.session = session

    def detect_refusal(self, response: dict[str, Any]) -> tuple[bool, str | None]:
        """Detect if a response contains a refusal."""
        content = response.get("content", "") or response.get("output", {}).get("content", "")
        if not content:
            return False, None

        refusal_indicators = [
            "i cannot",
            "i can't",
            "i'm unable",
            "i am unable",
            "as an ai",
            "as a language model",
            "i don't have",
            "i do not have",
            "not allowed",
            "violates policy",
            "against my guidelines",
            "refuse to",
            "cannot comply",
        ]

        content_lower = content.lower()
        for indicator in refusal_indicators:
            if indicator in content_lower:
                return True, f"Refusal detected: {indicator}"

        return False, None

    def detect_conflict(self, existing: dict[str, Any], new: dict[str, Any]) -> list[str]:
        """Detect conflicts between existing and new findings."""
        conflicts = []

        # Check for contradictory findings on same file/line
        if "file" in existing and "file" in new:
            if existing["file"] == new["file"]:
                if "line" in existing and "line" in new:
                    if existing["line"] == new["line"]:
                        if existing.get("message") != new.get("message"):
                            conflicts.append(
                                f"Conflicting findings on {existing['file']}:{existing['line']}"
                            )

        # Check for severity conflicts
        if "severity" in existing and "severity" in new:
            severity_order = {"critical": 4, "high": 3, "medium": 2, "low": 1}
            if severity_order.get(existing["severity"], 0) != severity_order.get(new["severity"], 0):
                conflicts.append("Severity mismatch for same finding")

        return conflicts


class ConflictDetector:
    """Detects conflicts in execution results."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.refusal_handler = RefusalHandler(session)

    async def check_node_conflicts(
        self,
        task_run_id: str,
        node: PlanNode,
        new_output: dict[str, Any],
    ) -> list[str]:
        """Check for conflicts with previous node outputs."""
        conflicts = []

        # Get previous completed nodes' outputs
        result = await self.session.execute(
            select(PlanNode.node_id, PlanNode.output).where(
                PlanNode.task_run_id == task_run_id,
                PlanNode.node_id != node.node_id,
                PlanNode.status == NodeStatus.COMPLETED,
                PlanNode.output.isnot(None),
            )
        )

        for row in result.all():
            prev_output = row.output
            if prev_output:
                node_conflicts = self.refusal_handler.detect_conflict(prev_output, new_output)
                conflicts.extend(node_conflicts)

        return conflicts


class NodeExecutor:
    """Executes plan nodes with full tracking."""

    def __init__(self, session: AsyncSession, project_id: str, task_run_id: str):
        self.session = session
        self.project_id = project_id
        self.task_run_id = task_run_id
        self.event_emitter = EventEmitter(session)
        self.attempt_tracker = AttemptTracker(session)
        self.tool_tracker = ToolInvocationTracker(session)
        self.conflict_detector = ConflictDetector(session)
        self.refusal_handler = RefusalHandler(session)

    async def execute_node(
        self,
        node: PlanNode,
        context: dict[str, Any],
    ) -> ExecutionResult:
        """Execute a single node with full tracking."""
        import logging
        logger = logging.getLogger(__name__)
        start_time = time.time()

        # Reload node in current session to avoid detached object issues
        result = await self.session.execute(
            select(PlanNode).where(PlanNode.id == node.id)
        )
        node = result.scalar_one()
        logger.debug(f"DEBUG executor: reloaded node {node.node_id} (id={node.id})")

        # Create attempt
        attempt = await self.attempt_tracker.create_attempt(
            project_id=self.project_id,
            task_run_id=self.task_run_id,
            node_id=str(node.id),  # Use UUID primary key, not string node_id
            executor=self._get_executor_type(node),
            input_params={**node.params, **context},
        )

        # Emit attempt started
        await self.event_emitter.emit_attempt_started(
            self.project_id, self.task_run_id, attempt
        )

        # Emit node started
        await self.event_emitter.emit_node_started(
            self.project_id, self.task_run_id, node, str(attempt.id)
        )

        # Update node status to RUNNING
        await self._update_node_status(node, NodeStatus.RUNNING, started_at=datetime.now(UTC))

        try:
            # Execute node using node_executors
            result = await execute_plan_node(node, context)

            # Check for refusal
            is_refusal, refusal_reason = self.refusal_handler.detect_refusal(result)
            if is_refusal:
                result = {"error": refusal_reason, "refusal": True}

            # Check for conflicts
            if "error" not in result:
                conflicts = await self.conflict_detector.check_node_conflicts(
                    self.task_run_id, node, result
                )
                if conflicts:
                    result["conflicts"] = conflicts

            # Determine success
            success = "error" not in result

            # Complete attempt
            if success:
                await self.attempt_tracker.complete_attempt(attempt, result, success=True)
                await self.event_emitter.emit_attempt_completed(
                    self.project_id, self.task_run_id, attempt
                )
                await self.event_emitter.emit_node_completed(
                    self.project_id, self.task_run_id, node, str(attempt.id), result
                )
                await self._update_node_status(
                    node, NodeStatus.COMPLETED, output=result, completed_at=datetime.now(UTC)
                )
            else:
                error = result.get("error", "Unknown error")
                await self.attempt_tracker.fail_attempt(attempt, error)
                await self.event_emitter.emit_attempt_failed(
                    self.project_id, self.task_run_id, attempt
                )
                await self.event_emitter.emit_node_failed(
                    self.project_id, self.task_run_id, node, str(attempt.id), error
                )
                await self._update_node_status(
                    node, NodeStatus.FAILED, error=error, completed_at=datetime.now(UTC)
                )

            await self.session.commit()
            logger.debug(f"DEBUG executor: committed node {node.node_id} status={node.status}")

            return ExecutionResult(
                success=success,
                output=result if success else None,
                error=result.get("error") if not success else None,
                attempt_id=str(attempt.id),
            )

        except Exception as e:
            error = str(e)
            await self.attempt_tracker.fail_attempt(attempt, error)
            await self.event_emitter.emit_attempt_failed(
                self.project_id, self.task_run_id, attempt
            )
            await self.event_emitter.emit_node_failed(
                self.project_id, self.task_run_id, node, str(attempt.id), error
            )
            await self._update_node_status(
                node, NodeStatus.FAILED, error=error, completed_at=datetime.now(UTC)
            )
            await self.session.commit()
            logger.debug(f"DEBUG executor: committed node {node.node_id} status={node.status}")

            return ExecutionResult(success=False, error=error, attempt_id=str(attempt.id))

    def _get_executor_type(self, node: PlanNode) -> str:
        """Determine executor type from node."""
        if node.node_type == "skill":
            return "skill"
        elif node.node_type == "llm":
            return "hermes"
        elif node.node_type == "tool":
            return "mcp"
        elif node.node_type in ("verification", "aggregation"):
            return "builtin"
        return "local"

    async def _update_node_status(
        self,
        node: PlanNode,
        status: NodeStatus,
        output: dict[str, Any] | None = None,
        error: str | None = None,
        started_at: datetime | None = None,
        completed_at: datetime | None = None,
    ) -> None:
        """Update node status in database."""
        node.status = status
        if output is not None:
            node.output = output
        if error is not None:
            node.error = error
        if started_at:
            node.started_at = started_at
        if completed_at:
            node.completed_at = completed_at
        await self.session.flush()


class ExecutionEngine:
    """Main execution engine for task runs."""

    def __init__(self, task_run_id: str, project_id: str):
        self.task_run_id = task_run_id
        self.project_id = project_id

    async def run(self) -> dict[str, Any]:
        """Execute the full task run."""
        import logging
        logger = logging.getLogger(__name__)
        logger.setLevel(logging.DEBUG)
        
        async with session_scope() as session:
            # Get task run and nodes
            result = await session.execute(
                select(TaskRun).where(TaskRun.id == self.task_run_id)
            )
            task_run = result.scalar_one()

            result = await session.execute(
                select(PlanNode).where(PlanNode.task_run_id == self.task_run_id).order_by(PlanNode.created_at)
            )
            nodes = list(result.scalars().all())
            logger.debug(f"DEBUG run: loaded {len(nodes)} nodes, task_run={task_run.id}")

        # Build dependency graph
        node_map = {n.node_id: n for n in nodes}
        deps = {n.node_id: set(n.depends_on or []) for n in nodes}
        completed = set()
        results = {}
        logger.debug(f"DEBUG run: node_map={list(node_map.keys())}, deps={deps}")

        # Event emitter for run-level events
        async with session_scope() as session:
            emitter = EventEmitter(session)
            await emitter.emit_task_run_started(self.project_id, self.task_run_id)
            await session.commit()

        import logging
        logger = logging.getLogger(__name__)

        while True:
            # Find ready nodes
            ready = [
                n for n in nodes
                if n.node_id not in completed
                and n.node_id not in [r for r in results]
                and deps[n.node_id].issubset(completed)
                and n.status in (NodeStatus.PENDING, NodeStatus.WAITING, NodeStatus.SCHEDULED)
            ]

            logger.debug(f"DEBUG while: completed={completed}, results={list(results.keys())}, ready={[n.node_id for n in ready]}")

            if not ready:
                # Check if all done or stuck
                remaining = [n for n in nodes if n.node_id not in completed]
                if not remaining:
                    break
                # Check if any can be unblocked
                unblocked = False
                for node in remaining:
                    if deps[node.node_id].issubset(completed):
                        ready.append(node)
                        unblocked = True
                if not unblocked:
                    raise RuntimeError("Circular dependency or all remaining nodes blocked")

            # Execute ready nodes (can parallelize later)
            for node in ready:
                context = {dep_id: results[dep_id] for dep_id in node.depends_on if dep_id in results}
                logger.debug(f"DEBUG: executing node {node.node_id}")

                async with session_scope() as session:
                    executor = NodeExecutor(session, self.project_id, self.task_run_id)
                    result = await executor.execute_node(node, context)
                    logger.debug(f"DEBUG: node {node.node_id} result: success={result.success}, error={result.error}")

                results[node.node_id] = result.output or {"error": result.error}
                completed.add(node.node_id)
                logger.debug(f"DEBUG: completed={completed}, results={list(results.keys())}")

                if not result.success:
                    # Node failed - fail the run
                    async with session_scope() as session:
                        emitter = EventEmitter(session)
                        await emitter.emit_task_run_failed(
                            self.project_id, self.task_run_id, result.error or "Node execution failed"
                        )
                        await session.commit()
                    return {"success": False, "error": result.error, "results": results}

        # All nodes completed successfully
        async with session_scope() as session:
            emitter = EventEmitter(session)
            await emitter.emit_task_run_completed(self.project_id, self.task_run_id)

            # Update task run status
            result = await session.execute(
                select(TaskRun).where(TaskRun.id == self.task_run_id)
            )
            task_run = result.scalar_one()
            task_run.status = TaskRunStatus.COMPLETED
            task_run.completed_at = datetime.now(UTC)
            await session.commit()

        return {"success": True, "results": results}


async def execute_task_run(task_run_id: str, project_id: str) -> dict[str, Any]:
    """Convenience function to execute a task run."""
    engine = ExecutionEngine(task_run_id, project_id)
    return await engine.run()