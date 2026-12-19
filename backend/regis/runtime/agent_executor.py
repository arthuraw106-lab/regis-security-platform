"""Agent execution runtime - connects agents to runtime adapters."""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass
from datetime import datetime, UTC
from typing import Any
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from regis.db.models import Agent, AgentRun, AgentRunStatus, AgentVersion, AgentVersionStatus
from regis.runtime.adapter import (
    AdapterRegistry,
    ApprovalResolution,
    RuntimeAdapter,
    StartRequest,
    StreamChunk,
    adapter_registry,
)
from regis.runtime.hermes_adapter import HermesAdapter, register_hermes_adapter

logger = logging.getLogger(__name__)


@dataclass
class AgentExecutionContext:
    """Context for agent execution."""

    agent: Agent
    version: AgentVersion
    run: AgentRun
    session: AsyncSession


class AgentExecutor:
    """Executes agent runs using registered runtime adapters."""

    def __init__(self, adapter_registry_: AdapterRegistry | None = None):
        self._adapters = adapter_registry_ or adapter_registry
        self._running_tasks: dict[str, asyncio.Task] = {}

    def register_adapter(self, adapter: RuntimeAdapter) -> None:
        """Register a runtime adapter."""
        self._adapters.register(adapter)

    async def execute_run(
        self,
        run_id: str,
        session: AsyncSession,
        background: bool = True,
    ) -> AgentRun:
        """Execute an agent run."""
        # Load run with relations
        run = await session.get(AgentRun, run_id)
        if not run:
            raise ValueError(f"Run not found: {run_id}")

        if run.status != AgentRunStatus.PENDING:
            raise ValueError(f"Run {run_id} is not in PENDING status: {run.status}")

        # Load agent and version
        agent = await session.get(Agent, run.agent_id)
        version = await session.get(AgentVersion, run.version_id)

        if not agent or not version:
            raise ValueError("Agent or version not found")

        if version.status != AgentVersionStatus.APPROVED:
            raise ValueError(f"Version {version.version} is not APPROVED")

        # Get runtime adapter
        adapter_name = run.runtime_adapter or "hermes"
        adapter = self._adapters.get(adapter_name)
        if not adapter:
            raise ValueError(f"Runtime adapter not found: {adapter_name}")

        # Update run status
        run.status = AgentRunStatus.RUNNING
        run.started_at = datetime.now(UTC)
        await session.commit()

        if background:
            # Run in background
            task = asyncio.create_task(self._execute_background(run_id, adapter, agent, version, run))
            self._running_tasks[run_id] = task
            task.add_done_callback(lambda t: self._running_tasks.pop(run_id, None))
            return run

        # Execute synchronously
        return await self._execute_sync(run_id, adapter, agent, version, run, session)

    async def _execute_background(
        self,
        run_id: str,
        adapter: RuntimeAdapter,
        agent: Agent,
        version: AgentVersion,
        run: AgentRun,
    ) -> None:
        """Execute agent run in background."""
        # Create new session for background task
        from regis.db.session import get_session_factory
        session_factory = get_session_factory()
        async with session_factory() as session:
            try:
                await self._execute_sync(run_id, adapter, agent, version, run, session)
            except Exception as e:
                logger.exception(f"Agent run {run_id} failed: {e}")
                run = await session.get(AgentRun, run_id)
                if run:
                    run.status = AgentRunStatus.FAILED
                    run.error = str(e)
                    run.completed_at = datetime.now(UTC)
                    await session.commit()

    async def _execute_sync(
        self,
        run_id: str,
        adapter: RuntimeAdapter,
        agent: Agent,
        version: AgentVersion,
        run: AgentRun,
        session: AsyncSession,
    ) -> AgentRun:
        """Execute agent run synchronously."""
        config = version.config

        # Build start request from agent config
        request = StartRequest(
            model=config.get("model", "default"),
            messages=[
                {"role": "system", "content": config.get("system_prompt", "")},
                {"role": "user", "content": json.dumps(run.input_data)},
            ],
            tools=config.get("tools"),
            skills=config.get("skills"),
            metadata={
                "agent_id": str(agent.id),
                "version_id": str(version.id),
                "run_id": run_id,
                "project_id": str(run.project_id),
            },
            approval_policy=config.get("approval_policy"),
            max_tokens=config.get("max_tokens"),
            temperature=config.get("temperature"),
            stream=True,
        )

        # Start execution
        response = await adapter.start(request)
        run.attempt_id = response.attempt_id

        # Stream and collect output
        output_chunks = []
        async for chunk in adapter.stream(response.attempt_id):
            output_chunks.append(chunk)
            if chunk.type == "approval_request":
                run.status = AgentRunStatus.WAITING_APPROVAL
                await session.commit()
                # Wait for approval resolution (would be triggered via API)
                # For now, auto-approve
                await adapter.resolve_approval(
                    response.attempt_id,
                    ApprovalResolution(
                        request_id=chunk.approval_request["request_id"],
                        approved=True,
                        reason="Auto-approved",
                    ),
                )
                run.status = AgentRunStatus.RUNNING
                await session.commit()

        # Get final status
        final_status = await adapter.status(response.attempt_id)

        # Build output
        output_data = self._build_output(output_chunks)

        # Update run
        run.status = self._map_status(final_status)
        run.output_data = output_data
        run.completed_at = datetime.now(UTC)

        # Calculate cost/tokens (placeholder)
        run.tokens_used = sum(
            len(str(c.content or "").split())
            for c in output_chunks
            if c.type == "content"
        )
        run.cost_usd = run.tokens_used * 0.000001  # placeholder

        await session.commit()
        await session.refresh(run)

        return run

    def _build_output(self, chunks: list[StreamChunk]) -> dict[str, Any]:
        """Build structured output from stream chunks."""
        content_parts = []
        tool_calls = []
        skill_results = []

        for chunk in chunks:
            if chunk.type == "content" and chunk.content:
                content_parts.append(chunk.content)
            elif chunk.type == "tool_call" and chunk.tool_call:
                tool_calls.append(chunk.tool_call)
            elif chunk.type == "skill_end" and chunk.skill_output:
                skill_results.append(
                    {
                        "skill": chunk.skill_name,
                        "input": chunk.skill_input,
                        "output": chunk.skill_output,
                    }
                )
            elif chunk.type == "error" and chunk.error:
                return {"error": chunk.error, "partial_content": "".join(content_parts)}

        return {
            "content": "".join(content_parts),
            "tool_calls": tool_calls,
            "skill_results": skill_results,
        }

    def _map_status(self, runtime_status) -> AgentRunStatus:
        """Map runtime status to agent run status."""
        mapping = {
            "starting": AgentRunStatus.RUNNING,
            "running": AgentRunStatus.RUNNING,
            "completed": AgentRunStatus.COMPLETED,
            "failed": AgentRunStatus.FAILED,
            "cancelled": AgentRunStatus.CANCELLED,
            "waiting_approval": AgentRunStatus.WAITING_APPROVAL,
        }
        return mapping.get(runtime_status.value if hasattr(runtime_status, "value") else str(runtime_status), AgentRunStatus.FAILED)

    async def cancel_run(self, run_id: str) -> bool:
        """Cancel a running agent run."""
        task = self._running_tasks.get(run_id)
        if task:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            return True

        # Try to cancel via adapter if we have attempt_id
        # Would need to load run from DB
        return False


# Global executor instance
_agent_executor: AgentExecutor | None = None


def get_agent_executor() -> AgentExecutor:
    """Get or create the global agent executor."""
    global _agent_executor
    if _agent_executor is None:
        _agent_executor = AgentExecutor(adapter_registry)
        # Register default adapters
        register_hermes_adapter()
    return _agent_executor