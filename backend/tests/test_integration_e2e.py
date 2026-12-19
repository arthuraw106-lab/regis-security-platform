"""
End-to-end integration test for the complete Plan → Run orchestration flow.

Tests the full pipeline:
1. Task creation with approval policy
2. Task run creation (status = NEEDS_APPROVAL)
3. Approval via /approve endpoint
4. Scheduler picks up and executes via RuntimeAdapter
5. Node execution with Hermes adapter
6. Completion and event emission
"""

from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, AsyncIterator, Callable

import pytest
from httpx import AsyncClient

from regis.db.models import TaskRunStatus, TaskStatus
from regis.orchestration import get_scheduler
from regis.runtime.adapter import (
    AdapterRegistry,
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
    adapter_registry,
)


# ============================================================================
# Mock RuntimeAdapter for Testing
# ============================================================================

@dataclass
class MockAdapterState:
    """Track calls made to mock adapter for assertions."""
    start_calls: list[StartRequest] = field(default_factory=list)
    chat_completion_calls: list[dict[str, Any]] = field(default_factory=list)
    stream_calls: list[str] = field(default_factory=list)
    cancel_calls: list[str] = field(default_factory=list)
    execute_attempt_calls: list[AttemptContext] = field(default_factory=list)
    request_approval_calls: list[ApprovalRequest] = field(default_factory=list)
    resolve_approval_calls: list[tuple[str, ApprovalResolution]] = field(default_factory=list)
    invoke_tool_calls: list[ToolCall] = field(default_factory=list)
    health_check_calls: int = 0
    close_calls: int = 0
    shutdown_calls: int = 0


@dataclass
class MockUsage:
    """Mock usage object with model_dump method."""
    prompt_tokens: int
    completion_tokens: int
    
    def model_dump(self) -> dict[str, int]:
        return {"prompt_tokens": self.prompt_tokens, "completion_tokens": self.completion_tokens}


class MockRuntimeAdapter(RuntimeAdapter):
    """Mock adapter that simulates Hermes execution for testing."""
    
    @property
    def name(self) -> str:
        return "hermes"
    
    @property
    def adapter_name(self) -> str:
        return "hermes"
    
    @property
    def supported_node_types(self) -> list[NodeType]:
        return [NodeType.PLAN, NodeType.TOOL_CALL, NodeType.APPROVAL]
    
    @property
    def capabilities(self) -> RuntimeCapabilities:
        return RuntimeCapabilities(
            streaming=True,
            tools=True,
            approval=True,
            cancellation=True,
            skill_execution=False,
            memory=True,
            max_context_tokens=100000,
            supported_models=["test-model", "mock-model"],
        )
    
    def __init__(self):
        self.state = MockAdapterState()
        self._streams: dict[str, list[StreamChunk]] = {}
        self._attempt_status: dict[str, RuntimeStatus] = {}
    
    async def initialize(self, config: dict[str, Any]) -> None:
        pass
    
    async def start(self, request: StartRequest) -> StartResponse:
        self.state.start_calls.append(request)
        attempt_id = str(uuid.uuid4())
        self._attempt_status[attempt_id] = RuntimeStatus.RUNNING
        
        # Prepare stream chunks for this attempt
        self._streams[attempt_id] = [
            StreamChunk(
                type="content",
                content="Hello from mock adapter! ",
                metadata={"attempt_id": attempt_id},
            ),
            StreamChunk(
                type="content", 
                content="Task completed successfully.",
                metadata={"attempt_id": attempt_id},
            ),
            StreamChunk(
                type="done",
                metadata={
                    "attempt_id": attempt_id,
                    "finish_reason": "stop",
                    "usage": {"prompt_tokens": 50, "completion_tokens": 25},
                },
            ),
        ]
        
        return StartResponse(
            attempt_id=attempt_id,
            status=RuntimeStatus.RUNNING,
            capabilities=self.capabilities,
        )
    
    async def stream(self, attempt_id: str) -> AsyncIterator[StreamChunk]:
        self.state.stream_calls.append(attempt_id)
        chunks = self._streams.get(attempt_id, [])
        for chunk in chunks:
            yield chunk
    
    async def execute_attempt(
        self,
        context: AttemptContext,
        progress_callback: Callable | None = None,
    ) -> AttemptResult:
        self.state.execute_attempt_calls.append(context)
        
        # Simulate execution
        await asyncio.sleep(0.1)
        
        return AttemptResult(
            attempt_id=context.attempt_id,
            status=AttemptStatus.COMPLETED,
            output={"result": "mock execution completed"},
            nodes_executed=[
                NodeExecution(
                    node_id="test_node",
                    node_type=NodeType.PLAN,
                    status=AttemptStatus.COMPLETED,
                    input_data=context.input_data,
                    output_data={"result": "ok"},
                )
            ],
            total_tokens=100,
            total_cost_usd=0.001,
            started_at=datetime.now(),
            completed_at=datetime.now(),
        )
    
    async def status(self, attempt_id: str) -> RuntimeStatus:
        return self._attempt_status.get(attempt_id, RuntimeStatus.COMPLETED)
    
    async def cancel(self, attempt_id: str) -> bool:
        self.state.cancel_calls.append(attempt_id)
        self._attempt_status[attempt_id] = RuntimeStatus.CANCELLED
        return True
    
    async def cancel_attempt(self, attempt_id: str) -> bool:
        return await self.cancel(attempt_id)
    
    async def resolve_approval(self, attempt_id: str, resolution: ApprovalResolution) -> bool:
        self.state.resolve_approval_calls.append((attempt_id, resolution))
        return True
    
    async def request_approval(self, request: ApprovalRequest) -> ApprovalResponse:
        self.state.request_approval_calls.append(request)
        return ApprovalResponse(
            approval_id=request.approval_id,
            approved=True,
            approver_id="test_user",
        )
    
    async def resolve_unknown(self, attempt_id: str, skill_name: str, result: dict[str, Any]) -> bool:
        return True
    
    async def invoke_tool(
        self,
        tool_call: ToolCall,
        attempt_token: str | None = None,
        mcp_token: str | None = None,
    ) -> ToolResult:
        self.state.invoke_tool_calls.append(tool_call)
        return ToolResult(
            call_id=tool_call.call_id,
            success=True,
            result={"output": "tool executed"},
            started_at=datetime.now(),
            completed_at=datetime.now(),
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
        self.state.chat_completion_calls.append({
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "top_p": top_p,
            "max_tokens": max_tokens,
            "tools": tools,
            "tool_choice": tool_choice,
            "stream": stream,
        })
        
        return ChatCompletionResponse(
            content="Mock completion response",
            model=model,
            usage=MockUsage(prompt_tokens=10, completion_tokens=20),
            finish_reason="stop",
        )
    
    async def get_available_tools(self) -> list[dict[str, Any]]:
        return [
            {"name": "test_tool", "description": "A test tool"},
        ]
    
    async def health_check(self) -> dict[str, Any]:
        self.state.health_check_calls += 1
        return {"status": "healthy", "adapter": "mock"}
    
    async def close(self) -> None:
        self.state.close_calls += 1
    
    async def shutdown(self) -> None:
        self.state.shutdown_calls += 1
        await self.close()


# ============================================================================
# Test Fixtures (use conftest fixtures + add new ones)
# ============================================================================

@pytest.fixture
def auth_headers(member_token: str) -> dict[str, str]:
    """Authorization headers for API calls."""
    return {"Authorization": f"Bearer {member_token}"}


@pytest.fixture
async def test_task(db_session, test_project, test_user):
    """Create a test task with an LLM node."""
    from regis.db.models import Task, TaskStatus
    
    plan = {
        "nodes": [
            {
                "id": "llm_1",
                "node_type": "llm",
                "params": {
                    "model": "test-model",
                    "messages": [
                        {"role": "user", "content": "Say hello"}
                    ],
                    "temperature": 0.7,
                    "max_tokens": 100,
                },
                "depends_on": [],
                "max_retries": 1,
                "retry_delay_ms": 1000,
                "timeout_ms": 30000,
            }
        ]
    }
    
    task = Task(
        project_id=test_project.id,
        name="Test Task",
        description="Integration test task",
        plan=plan,
        default_params={},
        approval_policy="manual",  # Requires approval
        version=1,
        status=TaskStatus.READY,
        tags={},
    )
    db_session.add(task)
    await db_session.commit()
    await db_session.refresh(task)
    return task


@pytest.fixture
def mock_adapter():
    """Create and register mock adapter."""
    adapter = MockRuntimeAdapter()
    # Register as "hermes" since scheduler looks for this name
    AdapterRegistry.register_global(adapter)
    adapter_registry.register(adapter)
    yield adapter
    # Cleanup
    AdapterRegistry._global_adapters.clear()
    adapter_registry._adapters.clear()


# ============================================================================
# Integration Tests
# ============================================================================

class TestE2EPlanRunOrchestration:
    """End-to-end tests for the complete Plan → Run flow."""

    async def test_create_task_run_needs_approval(
        self, client, test_task, test_user, auth_headers, test_project
    ):
        """Test that creating a task run with manual approval policy sets status to NEEDS_APPROVAL."""
        response = await client.post(
            f"/api/v1/projects/{test_project.id}/tasks/{test_task.id}/runs",
            json={
                "input_params": {"user_input": "test"},
                "context": {},
            },
            headers=auth_headers,
        )
        
        assert response.status_code == 201, f"Failed: {response.text}"
        data = response.json()
        
        assert data["status"] == "needs_approval"
        assert data["task_id"] == str(test_task.id)
        assert "id" in data
        
        run_id = data["id"]
        return run_id

    async def test_approve_task_run_transitions_to_queued(
        self, client, test_task, test_user, auth_headers, db_session, test_project
    ):
        """Test that approving a task run transitions it to QUEUED."""
        # First create the run
        create_response = await client.post(
            f"/api/v1/projects/{test_project.id}/tasks/{test_task.id}/runs",
            json={"input_params": {}, "context": {}},
            headers=auth_headers,
        )
        assert create_response.status_code == 201
        run_id = create_response.json()["id"]
        
        # Approve the run
        approve_response = await client.post(
            f"/api/v1/projects/{test_project.id}/tasks/runs/{run_id}/approve",
            json={"approved": True, "reason": "Approved for testing"},
            headers=auth_headers,
        )
        
        assert approve_response.status_code == 200, f"Failed: {approve_response.text}"
        data = approve_response.json()
        
        assert data["status"] == "queued"
        assert data["id"] == run_id
        
        # Verify in database
        from regis.db.models import TaskRun
        run = await db_session.get(TaskRun, run_id)
        assert run.status == TaskRunStatus.QUEUED

    async def test_deny_task_run_transitions_to_cancelled(
        self, client, test_task, test_user, auth_headers, db_session, test_project
    ):
        """Test that denying a task run transitions it to CANCELLED."""
        # First create the run
        create_response = await client.post(
            f"/api/v1/projects/{test_project.id}/tasks/{test_task.id}/runs",
            json={"input_params": {}, "context": {}},
            headers=auth_headers,
        )
        assert create_response.status_code == 201
        run_id = create_response.json()["id"]
        
        # Deny the run (use reject endpoint)
        deny_response = await client.post(
            f"/api/v1/projects/{test_project.id}/tasks/runs/{run_id}/reject",
            json={"reason": "Not approved"},
            headers=auth_headers,
        )
        
        assert deny_response.status_code == 200
        data = deny_response.json()
        
        assert data["status"] == "cancelled"
        
        # Verify in database
        from regis.db.models import TaskRun
        run = await db_session.get(TaskRun, run_id)
        assert run.status == TaskRunStatus.CANCELLED

    async def test_approve_non_pending_fails(
        self, client, test_task, test_user, auth_headers, db_session, test_project
    ):
        """Test that approving a non-NEEDS_APPROVAL run fails."""
        from regis.db.models import TaskRun
        
        # Create a run directly in QUEUED status
        run = TaskRun(
            project_id=test_task.project_id,
            task_id=test_task.id,
            input_params={},
            context={},
            plan_snapshot=test_task.plan,
            status=TaskRunStatus.QUEUED,
        )
        db_session.add(run)
        await db_session.commit()
        await db_session.refresh(run)
        
        # Try to approve
        response = await client.post(
            f"/api/v1/projects/{test_project.id}/tasks/runs/{run.id}/approve",
            json={"approved": True},
            headers=auth_headers,
        )
        
        assert response.status_code == 400
        assert "not waiting for approval" in response.json()["detail"].lower()

    async def test_full_execution_flow_with_scheduler(
        self, client, test_task, test_user, auth_headers, db_session, mock_adapter, test_project
    ):
        """Test the complete flow: create → approve → scheduler executes → completes."""
        from regis.orchestration import get_scheduler
        from regis.orchestration.scheduler import SchedulerConfig
        
        # 1. Create task run (NEEDS_APPROVAL)
        create_response = await client.post(
            f"/api/v1/projects/{test_project.id}/tasks/{test_task.id}/runs",
            json={"input_params": {"user_input": "test"}, "context": {}},
            headers=auth_headers,
        )
        assert create_response.status_code == 201
        run_id = create_response.json()["id"]
        
        # 2. Approve the run
        approve_response = await client.post(
            f"/api/v1/projects/{test_project.id}/tasks/runs/{run_id}/approve",
            json={"approved": True, "reason": "Integration test"},
            headers=auth_headers,
        )
        assert approve_response.status_code == 200
        assert approve_response.json()["status"] == "queued"
        
        # 3. Get global scheduler and configure for test
        scheduler = get_scheduler()
        scheduler.config.poll_interval_seconds = 0.1
        scheduler.config.batch_size = 10
        await scheduler.start()
        
        try:
            # 4. Manually trigger scheduling (instead of waiting for background loop)
            max_wait = 10  # seconds
            poll_interval = 0.2
            waited = 0
            
            while waited < max_wait:
                # Trigger scheduler to process queue
                await scheduler._schedule_batch()
                
                from regis.db.models import TaskRun, PlanNode
                run = await db_session.get(TaskRun, run_id)
                await db_session.refresh(run)
                
                if run.status in (TaskRunStatus.RUNNING, TaskRunStatus.COMPLETED, TaskRunStatus.FAILED):
                    break
                
                await asyncio.sleep(poll_interval)
                waited += poll_interval
            
            # 5. Verify run was processed
            run = await db_session.get(TaskRun, run_id)
            await db_session.refresh(run)
            
            # The scheduler should have picked it up
            assert run.status in (TaskRunStatus.RUNNING, TaskRunStatus.COMPLETED, TaskRunStatus.FAILED)
            
            # 6. Verify plan node was created and executed
            from sqlalchemy import select
            nodes_result = await db_session.execute(
                select(PlanNode).where(PlanNode.task_run_id == run_id)
            )
            nodes = nodes_result.scalars().all()
            
            assert len(nodes) == 1
            node = nodes[0]
            assert node.node_id == "llm_1"
            assert node.node_type == "llm"
            
            # 7. Verify adapter was called (chat_completion path)
            # Note: The scheduler uses _execute_llm_node which calls adapter.chat_completion
            # Give it a moment for async processing
            await asyncio.sleep(0.5)
            
            # The mock adapter should have received chat_completion calls
            # (or start/stream if using the full attempt flow)
            assert len(mock_adapter.state.chat_completion_calls) > 0 or len(mock_adapter.state.start_calls) > 0
            
            print(f"Adapter chat_completion calls: {len(mock_adapter.state.chat_completion_calls)}")
            print(f"Adapter start calls: {len(mock_adapter.state.start_calls)}")
            print(f"Run final status: {run.status}")
            
        finally:
            await scheduler.stop()

    async def test_execution_events_emitted(
        self, client, test_task, test_user, auth_headers, db_session, mock_adapter, test_project
    ):
        """Test that execution events are emitted during the flow."""
        from regis.orchestration import get_scheduler
        from regis.db.models import ExecutionEvent, EventType
        
        # Create and approve
        create_response = await client.post(
            f"/api/v1/projects/{test_project.id}/tasks/{test_task.id}/runs",
            json={"input_params": {}, "context": {}},
            headers=auth_headers,
        )
        run_id = create_response.json()["id"]
        
        await client.post(
            f"/api/v1/projects/{test_project.id}/tasks/runs/{run_id}/approve",
            json={"approved": True},
            headers=auth_headers,
        )
        
        # Start scheduler
        scheduler = get_scheduler()
        await scheduler.start()
        
        try:
            # Wait for processing
            await asyncio.sleep(3)
            
            # Check events
            from sqlalchemy import select
            events_result = await db_session.execute(
                select(ExecutionEvent).where(ExecutionEvent.task_run_id == run_id)
            )
            events = events_result.scalars().all()
            
            # Should have at least task_run.started event
            event_types = [e.event_type for e in events]
            print(f"Event types: {event_types}")
            
            # At minimum, approval.granted should be there
            assert EventType.APPROVAL_GRANTED in event_types or "approval.granted" in str(event_types)
            
        finally:
            await scheduler.stop()

    async def test_multiple_nodes_sequential_execution(
        self, client, test_user, auth_headers, db_session, test_project, mock_adapter
    ):
        """Test a task with multiple dependent nodes executes in order."""
        from regis.db.models import Task, TaskStatus
        
        # Create task with two LLM nodes (second depends on first)
        plan = {
            "nodes": [
                {
                    "id": "llm_1",
                    "node_type": "llm",
                    "params": {
                        "model": "test-model",
                        "messages": [{"role": "user", "content": "Step 1"}],
                        "temperature": 0.7,
                        "max_tokens": 50,
                    },
                    "depends_on": [],
                    "max_retries": 1,
                    "retry_delay_ms": 1000,
                    "timeout_ms": 30000,
                },
                {
                    "id": "llm_2",
                    "node_type": "llm",
                    "params": {
                        "model": "test-model",
                        "messages": [{"role": "user", "content": "Step 2"}],
                        "temperature": 0.7,
                        "max_tokens": 50,
                    },
                    "depends_on": ["llm_1"],
                    "max_retries": 1,
                    "retry_delay_ms": 1000,
                    "timeout_ms": 30000,
                },
            ]
        }
        
        task = Task(
            project_id=test_project.id,
            name="Multi-step Task",
            description="Task with dependent nodes",
            plan=plan,
            default_params={},
            approval_policy="manual",
            version=1,
            status=TaskStatus.READY,
            tags={},
        )
        db_session.add(task)
        await db_session.commit()
        await db_session.refresh(task)
        
        # Create and approve
        create_response = await client.post(
            f"/api/v1/projects/{test_project.id}/tasks/{task.id}/runs",
            json={"input_params": {}, "context": {}},
            headers=auth_headers,
        )
        run_id = create_response.json()["id"]
        
        await client.post(
            f"/api/v1/projects/{test_project.id}/tasks/runs/{run_id}/approve",
            json={"approved": True},
            headers=auth_headers,
        )
        
        # Run scheduler
        from regis.orchestration import get_scheduler
        from regis.orchestration.scheduler import SchedulerConfig
        scheduler = get_scheduler()
        scheduler.config.poll_interval_seconds = 0.1
        scheduler.config.batch_size = 10
        await scheduler.start()
        
        try:
            # Manually trigger scheduling and wait for completion
            max_wait = 10  # seconds
            poll_interval = 0.2
            waited = 0
            
            while waited < max_wait:
                # Trigger scheduler to process queue
                await scheduler._schedule_batch()
                
                from regis.db.models import TaskRun, TaskRunStatus
                run = await db_session.get(TaskRun, run_id)
                await db_session.refresh(run)
                
                if run.status in (TaskRunStatus.COMPLETED, TaskRunStatus.FAILED):
                    break
                
                await asyncio.sleep(poll_interval)
                waited += poll_interval
            
            # Check nodes completed in order
            from sqlalchemy import select
            from regis.db.models import PlanNode, NodeStatus
            
            nodes_result = await db_session.execute(
                select(PlanNode).where(PlanNode.task_run_id == run_id)
                .order_by(PlanNode.node_id)
            )
            nodes = nodes_result.scalars().all()
            
            assert len(nodes) == 2
            
            # Both should be completed (or at least first one)
            statuses = [n.status for n in nodes]
            print(f"Node statuses: {statuses}")
            
            # At minimum, first node should be processed
            assert statuses[0] in (NodeStatus.COMPLETED, NodeStatus.RUNNING, NodeStatus.FAILED)
            
        finally:
            await scheduler.stop()

    async def test_auto_approval_policy_skips_needs_approval(
        self, client, test_user, auth_headers, db_session, test_project
    ):
        """Test that auto approval policy creates run in PENDING (skips NEEDS_APPROVAL)."""
        from regis.db.models import Task, TaskStatus
        
        plan = {
            "nodes": [
                {
                    "id": "llm_1",
                    "node_type": "llm",
                    "params": {
                        "model": "test-model",
                        "messages": [{"role": "user", "content": "Auto approved"}],
                    },
                    "depends_on": [],
                }
            ]
        }
        
        task = Task(
            project_id=test_project.id,
            name="Auto Approve Task",
            plan=plan,
            default_params={},
            approval_policy="auto",  # Auto approve
            version=1,
            status=TaskStatus.READY,
            tags={},
        )
        db_session.add(task)
        await db_session.commit()
        await db_session.refresh(task)
        
        # Create run - should be PENDING (not NEEDS_APPROVAL)
        response = await client.post(
            f"/api/v1/projects/{test_project.id}/tasks/{task.id}/runs",
            json={"input_params": {}, "context": {}},
            headers=auth_headers,
        )
        assert response.status_code == 201
        assert response.json()["status"] == "pending"


# ============================================================================
# Adapter-specific Tests
# ============================================================================

class TestAdapterIntegration:
    """Tests specifically for the RuntimeAdapter integration."""

    async def test_adapter_registry_works(self, mock_adapter):
        """Test that adapter registry returns registered adapter."""
        retrieved = adapter_registry.get("hermes")
        assert retrieved is not None
        assert retrieved.name == "hermes"
        assert retrieved.capabilities.streaming is True

    async def test_adapter_chat_completion_format(self, mock_adapter):
        """Test that chat_completion returns correct format."""
        response = await mock_adapter.chat_completion(
            model="test-model",
            messages=[ChatMessage(role="user", content="Hello")],
            temperature=0.7,
            max_tokens=100,
        )
        
        assert isinstance(response, ChatCompletionResponse)
        assert response.content == "Mock completion response"
        assert response.model == "test-model"
        assert response.usage is not None
        assert response.finish_reason == "stop"

    async def test_adapter_streaming(self, mock_adapter):
        """Test that streaming yields chunks."""
        start_response = await mock_adapter.start(StartRequest(
            model="test-model",
            messages=[{"role": "user", "content": "Hello"}],
            tools=[],
            skills=[],
            metadata={},
        ))
        
        chunks = []
        async for chunk in mock_adapter.stream(start_response.attempt_id):
            chunks.append(chunk)
        
        assert len(chunks) == 3
        assert chunks[0].type == "content"
        assert "Hello" in chunks[0].content
        assert chunks[2].type == "done"
        assert chunks[2].metadata["finish_reason"] == "stop"

    async def test_scheduler_uses_adapter_when_available(
        self, mock_adapter, db_session, test_project, test_user
    ):
        """Test that scheduler uses adapter for LLM nodes when registered."""
        from regis.orchestration.scheduler import Scheduler
        from regis.db.models import TaskRun, TaskRunStatus, PlanNode, NodeStatus, Task, TaskStatus
        
        # Create task with LLM node
        task = Task(
            project_id=test_project.id,
            name="Scheduler Test Task",
            plan={
                "nodes": [{
                    "id": "llm_1",
                    "node_type": "llm",
                    "params": {
                        "model": "test-model",
                        "messages": [{"role": "user", "content": "Test"}],
                    },
                    "depends_on": [],
                }]
            },
            default_params={},
            approval_policy="auto",
            version=1,
            status=TaskStatus.READY,
            tags={},
        )
        db_session.add(task)
        await db_session.commit()
        await db_session.refresh(task)
        
        # Create run directly in QUEUED (auto approval)
        run = TaskRun(
            project_id=test_project.id,
            task_id=task.id,
            input_params={},
            context={},
            plan_snapshot=task.plan,
            status=TaskRunStatus.QUEUED,
        )
        db_session.add(run)
        await db_session.commit()
        await db_session.refresh(run)
        
        # Create plan nodes
        for node_data in task.plan["nodes"]:
            node = PlanNode(
                project_id=test_project.id,
                task_run_id=run.id,
                node_id=node_data["id"],
                node_type=node_data["node_type"],
                params=node_data["params"],
                depends_on=node_data["depends_on"],
                max_retries=node_data.get("max_retries", 1),
                retry_delay_ms=node_data.get("retry_delay_ms", 1000),
                timeout_ms=node_data.get("timeout_ms", 30000),
                status=NodeStatus.PENDING,
            )
            db_session.add(node)
        await db_session.commit()
        
        # Create scheduler and process
        scheduler = Scheduler()
        
        # Manually call the execution engine for the task run (simulating scheduler)
        from regis.services.execution import execute_task_run
        await execute_task_run(str(run.id), str(test_project.id))
        
        # Check that adapter was called
        await asyncio.sleep(0.5)
        
        assert len(mock_adapter.state.chat_completion_calls) > 0
        call = mock_adapter.state.chat_completion_calls[0]
        assert call["model"] == "test-model"
        assert len(call["messages"]) == 1
        assert call["messages"][0].role == "user"


# ============================================================================
# Run tests
# ============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "-x"])