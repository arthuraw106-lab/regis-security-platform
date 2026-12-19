"""Hermes Runtime Adapter implementation (P3-2).

Implements RuntimeAdapter interface using Hermes Agent as the execution backend
via stdio JSON-RPC (ACP protocol).
"""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, AsyncIterator, Callable

import httpx

from regis.runtime.adapter import (
    AdapterRegistry,
    adapter_registry,
    ApprovalRequest,
    ApprovalResponse,
    ApprovalResolution,
    AttemptContext,
    AttemptResult,
    AttemptStatus,
    ChatCompletionResponse,
    ChatMessage,
    NodeExecution,
    NodeType,
    RuntimeAdapter,
    RuntimeCapabilities,
    RuntimeStatus,
    StartRequest,
    StartResponse,
    StreamChunk,
    ToolCall,
    ToolResult,
)


@dataclass
class HermesAttempt:
    """Internal tracking for a Hermes execution attempt."""

    attempt_id: str
    request: StartRequest
    status: RuntimeStatus = RuntimeStatus.STARTING
    process: asyncio.subprocess.Process | None = None
    websocket: Any = None
    queue: asyncio.Queue[StreamChunk] = field(default_factory=asyncio.Queue)
    approval_events: dict[str, asyncio.Event] = field(default_factory=dict)
    approval_results: dict[str, ApprovalResponse] = field(default_factory=dict)
    unknown_skill_events: dict[str, asyncio.Event] = field(default_factory=dict)
    unknown_skill_results: dict[str, dict[str, Any]] = field(default_factory=dict)
    error: str | None = None
    completed: asyncio.Event = field(default_factory=asyncio.Event)


class HermesAdapter(RuntimeAdapter):
    """Hermes runtime adapter using Hermes Agent as the execution environment."""

    def __init__(
        self,
        hermes_root: str | None = None,
        python_path: str | None = None,
        default_model: str = "auto",
        timeout: float = 300.0,
    ):
        self._hermes_root = Path(hermes_root or os.environ.get("HERMES_ROOT", "/home/ubuntu/.hermes/hermes-agent"))
        self._python_path = python_path or os.environ.get("HERMES_PYTHON", "/home/ubuntu/.hermes/tools/python-3.14.9+20261021-linux-x64/bin/python3")
        self._default_model = default_model
        self._timeout = timeout
        self._client: httpx.AsyncClient | None = None
        self._attempts: dict[str, HermesAttempt] = {}
        self._initialized = False

    @property
    def name(self) -> str:
        return "hermes"

    @property
    def adapter_name(self) -> str:
        return "hermes"

    @property
    def supported_node_types(self) -> list[NodeType]:
        return [
            NodeType.PLAN,
            NodeType.TOOL_CALL,
            NodeType.APPROVAL,
            NodeType.VERIFICATION,
            NodeType.AGGREGATION,
            NodeType.CONDITIONAL,
            NodeType.LOOP,
            NodeType.PARALLEL,
        ]

    @property
    def capabilities(self) -> RuntimeCapabilities:
        return RuntimeCapabilities(
            streaming=True,
            tools=True,
            approval=True,
            cancellation=True,
            skill_execution=True,
            memory=True,
            max_context_tokens=200000,
            supported_models=["*"],
        )

    async def initialize(self, config: dict[str, Any]) -> None:
        """Initialize the Hermes adapter."""
        if self._initialized:
            return

        # Verify Hermes installation
        if not (self._hermes_root / "cli.py").exists():
            raise RuntimeError(f"Hermes not found at {self._hermes_root}")

        if not Path(self._python_path).exists():
            raise RuntimeError(f"Hermes Python not found at {self._python_path}")

        # Verify we can import agent module
        result = subprocess.run(
            [self._python_path, "-c", "import sys; sys.path.insert(0, '/home/ubuntu/.hermes/hermes-agent'); import agent; print('OK')"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode != 0:
            raise RuntimeError(f"Hermes agent module not importable: {result.stderr}")

        self._initialized = True

    async def start(self, request: StartRequest) -> StartResponse:
        """Start a new execution attempt via Hermes."""
        if not self._initialized:
            await self.initialize({})

        attempt_id = str(uuid.uuid4())
        attempt = HermesAttempt(attempt_id=attempt_id, request=request)
        self._attempts[attempt_id] = attempt

        # Prepare the execution payload for Hermes
        payload = {
            "model": request.model or self._default_model,
            "messages": request.messages,
            "tools": request.tools or [],
            "skills": request.skills or [],
            "metadata": request.metadata or {},
            "approval_policy": request.approval_policy,
            "max_tokens": request.max_tokens,
            "temperature": request.temperature,
            "stream": request.stream,
        }

        attempt.status = RuntimeStatus.RUNNING

        # Start the background task to execute via Hermes
        asyncio.create_task(self._execute_hermes(attempt, payload))

        return StartResponse(
            attempt_id=attempt_id,
            status=attempt.status,
            capabilities=self.capabilities,
        )

    async def _execute_hermes(self, attempt: HermesAttempt, payload: dict[str, Any]) -> None:
        """Execute the request via Hermes CLI."""
        # Build Hermes CLI command
        cmd = [
            self._python_path,
            "-m", "hermes_cli.main",
            "-z", payload["messages"][-1].get("content", "") if payload["messages"] else "",
            "chat",
        ]

        if payload["model"]:
            cmd.extend(["--model", payload["model"]])
        if payload["max_tokens"]:
            cmd.extend(["--max-tokens", str(payload["max_tokens"])])
        if payload["temperature"]:
            cmd.extend(["--temperature", str(payload["temperature"])])

        try:
            # Start subprocess
            process = await asyncio.create_subprocess_exec(
                *cmd,
                cwd=str(self._hermes_root),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                stdin=asyncio.subprocess.PIPE,
            )
            attempt.process = process

            # Read stdout line by line
            while True:
                line = await process.stdout.readline()
                if not line:
                    break

                line = line.decode().strip()
                if not line:
                    continue

                # Parse Hermes output
                if line.startswith("{"):
                    try:
                        data = json.loads(line)
                        chunk = self._parse_hermes_chunk(data)
                        await attempt.queue.put(chunk)
                        self._handle_special_chunks(attempt, chunk)
                    except json.JSONDecodeError:
                        await attempt.queue.put(StreamChunk(type="content", content=line))
                else:
                    await attempt.queue.put(StreamChunk(type="content", content=line))

            # Wait for process completion
            await process.wait()
            if process.returncode == 0:
                attempt.status = RuntimeStatus.COMPLETED
            else:
                attempt.status = RuntimeStatus.FAILED
                stderr = await process.stderr.read()
                attempt.error = stderr.decode() if stderr else "Process failed"

            await attempt.queue.put(StreamChunk(type="status", status=attempt.status))

        except asyncio.CancelledError:
            attempt.status = RuntimeStatus.CANCELLED
            if attempt.process:
                attempt.process.terminate()
            await attempt.queue.put(StreamChunk(type="status", status=RuntimeStatus.CANCELLED))
            raise
        except Exception as e:
            attempt.error = str(e)
            attempt.status = RuntimeStatus.FAILED
            await attempt.queue.put(StreamChunk(type="error", error=str(e), status=RuntimeStatus.FAILED))
        finally:
            attempt.completed.set()

    def _parse_hermes_chunk(self, data: dict[str, Any]) -> StreamChunk:
        """Parse a Hermes JSON output into our StreamChunk format."""
        chunk_type = data.get("type", "content")

        if chunk_type == "content":
            return StreamChunk(
                type="content",
                content=data.get("content", ""),
                metadata=data.get("metadata"),
            )
        elif chunk_type == "tool_call":
            return StreamChunk(
                type="tool_call",
                tool_call=data.get("tool_call"),
                metadata=data.get("metadata"),
            )
        elif chunk_type == "tool_result":
            return StreamChunk(
                type="tool_result",
                tool_result=data.get("tool_result"),
                metadata=data.get("metadata"),
            )
        elif chunk_type == "skill_start":
            return StreamChunk(
                type="skill_start",
                skill_name=data.get("skill_name"),
                skill_input=data.get("skill_input"),
                metadata=data.get("metadata"),
            )
        elif chunk_type == "skill_end":
            return StreamChunk(
                type="skill_end",
                skill_name=data.get("skill_name"),
                skill_output=data.get("skill_output"),
                metadata=data.get("metadata"),
            )
        elif chunk_type == "approval_request":
            return StreamChunk(
                type="approval_request",
                approval_request=data.get("approval_request"),
                metadata=data.get("metadata"),
            )
        elif chunk_type == "status":
            status_str = data.get("status", "running")
            try:
                status = RuntimeStatus(status_str)
            except ValueError:
                status = RuntimeStatus.RUNNING
            return StreamChunk(
                type="status",
                status=status,
                metadata=data.get("metadata"),
            )
        elif chunk_type == "error":
            return StreamChunk(
                type="error",
                error=data.get("error"),
                status=RuntimeStatus.FAILED,
                metadata=data.get("metadata"),
            )
        else:
            return StreamChunk(
                type=chunk_type,
                content=data.get("content"),
                metadata=data.get("metadata"),
            )

    def _handle_special_chunks(self, attempt: HermesAttempt, chunk: StreamChunk) -> None:
        """Handle chunks that require special processing (approvals, unknown skills)."""
        if chunk.type == "approval_request" and chunk.approval_request:
            request_id = chunk.approval_request.get("request_id")
            if request_id:
                attempt.approval_events[request_id] = asyncio.Event()

        elif chunk.type == "skill_start" and chunk.skill_name:
            # Check if this is an unknown skill
            pass

    async def stream(self, attempt_id: str) -> AsyncIterator[StreamChunk]:
        """Stream execution output."""
        attempt = self._attempts.get(attempt_id)
        if not attempt:
            yield StreamChunk(type="error", error="Attempt not found", status=RuntimeStatus.FAILED)
            return

        # Yield initial status
        yield StreamChunk(type="status", status=attempt.status)

        while not attempt.completed.is_set() or not attempt.queue.empty():
            try:
                chunk = await asyncio.wait_for(attempt.queue.get(), timeout=1.0)
                yield chunk
            except asyncio.TimeoutError:
                if attempt.completed.is_set():
                    break
                continue

    async def execute_attempt(
        self,
        context: AttemptContext,
        progress_callback: Callable | None = None,
    ) -> AttemptResult:
        """Execute a task attempt via Hermes."""
        attempt_id = context.attempt_id
        started_at = datetime.now()

        # Build task prompt from context
        prompt = self._build_prompt(context)

        # Start execution
        start_request = StartRequest(
            model=context.config.get("model", self._default_model),
            messages=[{"role": "user", "content": prompt}],
            tools=context.config.get("tools"),
            skills=context.config.get("skills"),
            metadata={"task_run_id": context.task_run_id, "project_id": context.project_id},
        )

        await self.start(start_request)

        # Collect results
        nodes_executed: list[NodeExecution] = []
        total_tokens = 0
        total_cost = 0.0
        final_output = {}
        final_status = AttemptStatus.RUNNING
        error = None

        try:
            async for chunk in self.stream(attempt_id):
                if progress_callback:
                    await progress_callback(chunk)

                # Process chunks into node executions
                node = self._chunk_to_node(chunk, attempt_id)
                if node:
                    nodes_executed.append(node)

                # Update totals from metadata
                if chunk.metadata:
                    total_tokens += chunk.metadata.get("tokens", 0)
                    total_cost += chunk.metadata.get("cost", 0.0)

                # Check for completion
                if chunk.type == "status" and chunk.status in (RuntimeStatus.COMPLETED, RuntimeStatus.FAILED):
                    final_status = AttemptStatus.COMPLETED if chunk.status == RuntimeStatus.COMPLETED else AttemptStatus.FAILED
                    if chunk.error:
                        error = chunk.error
                    break

        except Exception as e:
            final_status = AttemptStatus.FAILED
            error = str(e)

        completed_at = datetime.now()

        return AttemptResult(
            attempt_id=attempt_id,
            status=final_status,
            output=final_output,
            nodes_executed=nodes_executed,
            total_tokens=total_tokens,
            total_cost_usd=total_cost,
            error=error,
            started_at=started_at,
            completed_at=completed_at,
        )

    def _build_prompt(self, context: AttemptContext) -> str:
        """Build prompt from attempt context."""
        task_def = context.task_definition
        input_data = context.input_data

        prompt_parts = [
            f"Task: {task_def.get('name', 'Unknown')}",
            f"Description: {task_def.get('description', 'No description')}",
            f"Input: {json.dumps(input_data, indent=2)}",
        ]

        if context.config.get("instructions"):
            prompt_parts.append(f"Instructions: {context.config['instructions']}")

        return "\n\n".join(prompt_parts)

    def _chunk_to_node(self, chunk: StreamChunk, attempt_id: str) -> NodeExecution | None:
        """Convert stream chunk to node execution."""
        node_id = str(uuid.uuid4())
        now = datetime.now()

        if chunk.type == "tool_call" and chunk.tool_call:
            return NodeExecution(
                node_id=node_id,
                node_type=NodeType.TOOL_CALL,
                status=AttemptStatus.RUNNING,
                input_data=chunk.tool_call.get("arguments", {}),
                tool_calls=[ToolCall(
                    tool_name=chunk.tool_call.get("name", ""),
                    arguments=chunk.tool_call.get("arguments", {}),
                    call_id=chunk.tool_call.get("id", node_id),
                )],
                started_at=now,
                metadata=chunk.metadata or {},
            )
        elif chunk.type == "tool_result" and chunk.tool_result:
            return NodeExecution(
                node_id=node_id,
                node_type=NodeType.TOOL_CALL,
                status=AttemptStatus.COMPLETED if chunk.tool_result.get("success", True) else AttemptStatus.FAILED,
                output_data=chunk.tool_result.get("result", {}),
                tool_results=[ToolResult(
                    call_id=chunk.tool_result.get("call_id", node_id),
                    success=chunk.tool_result.get("success", True),
                    result=chunk.tool_result.get("result"),
                    error=chunk.tool_result.get("error"),
                    completed_at=now,
                )],
                completed_at=now,
                metadata=chunk.metadata or {},
            )
        elif chunk.type == "approval_request" and chunk.approval_request:
            return NodeExecution(
                node_id=node_id,
                node_type=NodeType.APPROVAL,
                status=AttemptStatus.NEEDS_APPROVAL,
                input_data=chunk.approval_request,
                started_at=now,
                metadata=chunk.metadata or {},
            )

        return None

    async def status(self, attempt_id: str) -> RuntimeStatus:
        """Get current execution status."""
        attempt = self._attempts.get(attempt_id)
        if not attempt:
            return RuntimeStatus.FAILED
        return attempt.status

    async def cancel(self, attempt_id: str) -> bool:
        """Cancel a running execution."""
        attempt = self._attempts.get(attempt_id)
        if not attempt:
            return False

        if attempt.status in (RuntimeStatus.COMPLETED, RuntimeStatus.FAILED, RuntimeStatus.CANCELLED):
            return False

        attempt.status = RuntimeStatus.CANCELLED
        attempt.completed.set()

        # Notify any waiting approval/unknown skill events
        for event in attempt.approval_events.values():
            event.set()
        for event in attempt.unknown_skill_events.values():
            event.set()

        if attempt.process:
            attempt.process.terminate()

        await attempt.queue.put(StreamChunk(type="status", status=RuntimeStatus.CANCELLED))
        return True

    async def cancel_attempt(self, attempt_id: str) -> bool:
        """Cancel a running attempt (alias for cancel)."""
        return await self.cancel(attempt_id)

    async def resolve_approval(self, attempt_id: str, resolution: ApprovalResponse) -> bool:
        """Resolve an approval request."""
        attempt = self._attempts.get(attempt_id)
        if not attempt:
            return False

        attempt.approval_results[resolution.approval_id] = resolution
        event = attempt.approval_events.get(resolution.approval_id)
        if event:
            event.set()
        return True

    async def request_approval(self, request: ApprovalRequest) -> ApprovalResponse:
        """Request human approval for a node."""
        # Create a future that will be resolved by resolve_approval
        future = asyncio.get_event_loop().create_future()
        # Store in a global dict or pass through context
        # For now, return a default response
        return ApprovalResponse(
            approval_id=request.approval_id,
            approved=False,
            approver_id="system",
            comment="Auto-denied (no approval handler)",
        )

    async def resolve_unknown(self, attempt_id: str, skill_name: str, result: dict[str, Any]) -> bool:
        """Provide result for unknown skill/tool."""
        attempt = self._attempts.get(attempt_id)
        if not attempt:
            return False

        attempt.unknown_skill_results[skill_name] = result
        event = attempt.unknown_skill_events.get(skill_name)
        if event:
            event.set()
        return True

    async def invoke_tool(
        self,
        tool_call: ToolCall,
        attempt_token: str | None = None,
        mcp_token: str | None = None,
    ) -> ToolResult:
        """Invoke a tool via Hermes tool executor."""
        # In a real implementation, this would call Hermes tool_executor
        # For now, return a placeholder
        return ToolResult(
            call_id=tool_call.call_id,
            success=False,
            error=f"Tool {tool_call.tool_name} not implemented in Hermes adapter",
        )

    async def chat_completion(
        self,
        model: str,
        messages: list[ChatMessage],
        temperature: float | None = None,
        top_p: float | None = None,
        max_tokens: int | None = None,
        tools: list[dict[str, Any]] | None = None,
        tool_choice: str | dict[str, Any] | None = None,
        stream: bool = False,
    ) -> ChatCompletionResponse:
        """Execute a chat completion request via Hermes."""
        if not self._initialized:
            await self.initialize({})

        # Convert messages to Hermes format
        hermes_messages = []
        for msg in messages:
            hermes_messages.append({
                "role": msg.role,
                "content": msg.content,
                "tool_calls": msg.tool_calls,
                "tool_call_id": msg.tool_call_id,
                "name": msg.name,
            })

        # Prepare the execution payload for Hermes
        payload = {
            "model": model or self._default_model,
            "messages": hermes_messages,
            "tools": tools or [],
            "metadata": {},
            "max_tokens": max_tokens,
            "temperature": temperature,
            "stream": stream,
        }

        attempt_id = str(uuid.uuid4())
        attempt = HermesAttempt(attempt_id=attempt_id, request=StartRequest(
            model=model or self._default_model,
            messages=hermes_messages,
            tools=tools or [],
            skills=[],
            metadata={},
            max_tokens=max_tokens,
            temperature=temperature,
            stream=stream,
        ))
        self._attempts[attempt_id] = attempt

        # Execute via Hermes
        await self._execute_hermes(attempt, payload)

        # Collect final response
        final_content = ""
        final_usage = None
        final_tool_calls = None
        finish_reason = "stop"

        # Stream and collect
        async for chunk in self.stream(attempt_id):
            if chunk.type == "content" and chunk.content:
                final_content += chunk.content
            elif chunk.type == "tool_call" and chunk.tool_call:
                if final_tool_calls is None:
                    final_tool_calls = []
                final_tool_calls.append(chunk.tool_call)
            elif chunk.metadata:
                if "usage" in chunk.metadata:
                    final_usage = chunk.metadata["usage"]
                if "finish_reason" in chunk.metadata:
                    finish_reason = chunk.metadata["finish_reason"]

        # Clean up
        del self._attempts[attempt_id]

        return ChatCompletionResponse(
            content=final_content,
            model=model or self._default_model,
            usage=final_usage,
            tool_calls=final_tool_calls,
            finish_reason=finish_reason,
        )

    async def get_available_tools(self) -> list[dict[str, Any]]:
        """Get list of available tools from Hermes."""
        # Would query Hermes tool registry
        return [
            {"name": "codex", "description": "Codex CLI tool"},
            {"name": "browser", "description": "Browser automation"},
            {"name": "terminal", "description": "Terminal execution"},
            {"name": "mcp", "description": "MCP server tools"},
        ]

    async def health_check(self) -> dict[str, Any]:
        """Health check for the adapter."""
        try:
            # Check Hermes installation
            result = subprocess.run(
                [self._python_path, "-c", "import sys; sys.path.insert(0, '/home/ubuntu/.hermes/hermes-agent'); import agent; print('OK')"],
                capture_output=True,
                text=True,
                timeout=10,
            )
            healthy = result.returncode == 0
            return {
                "status": "healthy" if healthy else "unhealthy",
                "adapter": "hermes",
                "hermes_root": str(self._hermes_root),
                "python_path": self._python_path,
                "details": result.stdout if healthy else result.stderr,
            }
        except Exception as e:
            return {
                "status": "unhealthy",
                "adapter": "hermes",
                "error": str(e),
            }

    async def close(self) -> None:
        """Clean up resources."""
        for attempt in self._attempts.values():
            if attempt.status == RuntimeStatus.RUNNING:
                await self.cancel(attempt.attempt_id)

        if self._client:
            await self._client.aclose()
            self._client = None
        self._attempts.clear()

    async def shutdown(self) -> None:
        """Graceful shutdown of the adapter."""
        await self.close()


def register_hermes_adapter(
    hermes_root: str | None = None,
    python_path: str | None = None,
    default_model: str = "auto",
) -> HermesAdapter:
    """Create and register a Hermes adapter."""
    adapter = HermesAdapter(
        hermes_root=hermes_root,
        python_path=python_path,
        default_model=default_model,
    )
    AdapterRegistry.register_global(adapter)
    adapter_registry.register(adapter)
    return adapter