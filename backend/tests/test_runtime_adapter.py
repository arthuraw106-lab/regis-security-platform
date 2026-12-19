"""Contract tests for RuntimeAdapter (P3-2).

All RuntimeAdapter implementations must pass these tests.
"""

from __future__ import annotations

import pytest
from typing import Any
from collections.abc import AsyncIterator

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
)


class MockRuntimeAdapter(RuntimeAdapter):
    """Mock adapter for contract testing."""

    def __init__(self):
        self._initialized = False
        self._healthy = True

    @property
    def name(self) -> str:
        return "mock"

    @property
    def adapter_name(self) -> str:
        return "mock"

    @property
    def supported_node_types(self) -> list[NodeType]:
        return [
            NodeType.PLAN,
            NodeType.TOOL_CALL,
            NodeType.APPROVAL,
            NodeType.VERIFICATION,
        ]

    @property
    def capabilities(self) -> RuntimeCapabilities:
        return RuntimeCapabilities(
            streaming=True,
            tools=True,
            approval=True,
            cancellation=True,
        )

    async def initialize(self, config: dict[str, Any]) -> None:
        self._initialized = True

    async def start(self, request: StartRequest) -> StartResponse:
        return StartResponse(
            attempt_id="test-attempt",
            status=RuntimeStatus.RUNNING,
            capabilities=self.capabilities,
        )

    async def stream(self, attempt_id: str) -> AsyncIterator[StreamChunk]:
        yield StreamChunk(type="status", status=RuntimeStatus.COMPLETED)

    async def execute_attempt(
        self,
        context: AttemptContext,
        progress_callback: callable | None = None,
    ) -> AttemptResult:
        return AttemptResult(
            attempt_id=context.attempt_id,
            status=AttemptStatus.COMPLETED,
            output={"result": "success"},
            started_at=context.input_data.get("started_at"),
            completed_at=context.input_data.get("completed_at"),
        )

    async def status(self, attempt_id: str) -> RuntimeStatus:
        return RuntimeStatus.COMPLETED

    async def cancel(self, attempt_id: str) -> bool:
        return True

    async def cancel_attempt(self, attempt_id: str) -> bool:
        return await self.cancel(attempt_id)

    async def resolve_approval(self, attempt_id: str, resolution: ApprovalResolution) -> bool:
        return True

    async def request_approval(self, request: ApprovalRequest) -> ApprovalResponse:
        return ApprovalResponse(
            approval_id=request.approval_id,
            approved=True,
            approver_id="test",
        )

    async def resolve_unknown(self, attempt_id: str, skill_name: str, result: dict[str, Any]) -> bool:
        return True

    async def invoke_tool(
        self,
        tool_call: ToolCall,
        attempt_token: str | None = None,
        mcp_token: str | None = None,
    ) -> ToolResult:
        return ToolResult(
            call_id=tool_call.call_id,
            success=True,
            result={"output": "tool result"},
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
        return ChatCompletionResponse(
            content="mock response",
            model=model,
            usage={"prompt_tokens": 10, "completion_tokens": 20},
        )

    async def get_available_tools(self) -> list[dict[str, Any]]:
        return [
            {"name": "test_tool", "description": "Test tool"},
        ]

    async def health_check(self) -> dict[str, Any]:
        return {"status": "healthy" if self._healthy else "unhealthy", "adapter": "mock"}

    async def close(self) -> None:
        pass

    async def shutdown(self) -> None:
        await self.close()


class TestRuntimeAdapterContract:
    """Contract tests that all RuntimeAdapter implementations must pass."""

    @pytest.fixture
    def adapter(self) -> RuntimeAdapter:
        return MockRuntimeAdapter()

    @pytest.fixture
    def sample_context(self) -> AttemptContext:
        return AttemptContext(
            attempt_id="test-attempt-1",
            task_run_id="test-run-1",
            project_id="test-project",
            user_id="test-user",
            task_definition={"name": "test_task", "version": "1.0"},
            input_data={"input": "test"},
        )

    @pytest.mark.asyncio
    async def test_adapter_name_property(self, adapter: RuntimeAdapter):
        """Adapter has a name property."""
        assert hasattr(adapter, "name")
        assert isinstance(adapter.name, str)
        assert len(adapter.name) > 0

    @pytest.mark.asyncio
    async def test_adapter_name_alias(self, adapter: RuntimeAdapter):
        """Adapter has adapter_name alias."""
        assert hasattr(adapter, "adapter_name")
        assert adapter.adapter_name == adapter.name

    @pytest.mark.asyncio
    async def test_supported_node_types(self, adapter: RuntimeAdapter):
        """Adapter declares supported node types."""
        assert hasattr(adapter, "supported_node_types")
        assert isinstance(adapter.supported_node_types, list)
        assert len(adapter.supported_node_types) > 0
        for nt in adapter.supported_node_types:
            assert isinstance(nt, NodeType)

    @pytest.mark.asyncio
    async def test_capabilities_property(self, adapter: RuntimeAdapter):
        """Adapter has capabilities property."""
        assert hasattr(adapter, "capabilities")
        assert isinstance(adapter.capabilities, RuntimeCapabilities)

    @pytest.mark.asyncio
    async def test_initialize(self, adapter: RuntimeAdapter):
        """Adapter can be initialized."""
        await adapter.initialize({})
        assert True

    @pytest.mark.asyncio
    async def test_start_returns_response(self, adapter: RuntimeAdapter):
        """start returns StartResponse."""
        request = StartRequest(
            model="test-model",
            messages=[{"role": "user", "content": "test"}],
        )
        response = await adapter.start(request)
        assert isinstance(response, StartResponse)
        assert response.attempt_id is not None
        assert isinstance(response.status, RuntimeStatus)
        assert isinstance(response.capabilities, RuntimeCapabilities)

    @pytest.mark.asyncio
    async def test_stream_yields_chunks(self, adapter: RuntimeAdapter):
        """stream yields StreamChunk objects."""
        chunks = []
        async for chunk in adapter.stream("test-attempt"):
            chunks.append(chunk)
            assert isinstance(chunk, StreamChunk)
        assert len(chunks) > 0

    @pytest.mark.asyncio
    async def test_execute_attempt_returns_result(self, adapter: RuntimeAdapter, sample_context: AttemptContext):
        """execute_attempt returns AttemptResult."""
        result = await adapter.execute_attempt(sample_context)
        assert isinstance(result, AttemptResult)
        assert result.attempt_id == sample_context.attempt_id
        assert isinstance(result.status, AttemptStatus)

    @pytest.mark.asyncio
    async def test_status_returns_runtime_status(self, adapter: RuntimeAdapter):
        """status returns RuntimeStatus."""
        status = await adapter.status("test-attempt")
        assert isinstance(status, RuntimeStatus)

    @pytest.mark.asyncio
    async def test_cancel_returns_bool(self, adapter: RuntimeAdapter):
        """cancel returns bool."""
        result = await adapter.cancel("test-attempt")
        assert isinstance(result, bool)

    @pytest.mark.asyncio
    async def test_cancel_attempt_alias(self, adapter: RuntimeAdapter):
        """cancel_attempt is alias for cancel."""
        result = await adapter.cancel_attempt("test-attempt")
        assert isinstance(result, bool)

    @pytest.mark.asyncio
    async def test_resolve_approval(self, adapter: RuntimeAdapter):
        """resolve_approval returns bool."""
        from regis.runtime.adapter import ApprovalResolution
        resolution = ApprovalResolution(request_id="req-1", approved=True)
        result = await adapter.resolve_approval("test-attempt", resolution)
        assert isinstance(result, bool)

    @pytest.mark.asyncio
    async def test_request_approval(self, adapter: RuntimeAdapter):
        """request_approval returns ApprovalResponse."""
        request = ApprovalRequest(
            approval_id="approval-1",
            node_id="node-1",
            title="Test",
            description="Test approval",
            payload={},
        )
        response = await adapter.request_approval(request)
        assert isinstance(response, ApprovalResponse)
        assert response.approval_id == request.approval_id
        assert isinstance(response.approved, bool)

    @pytest.mark.asyncio
    async def test_resolve_unknown(self, adapter: RuntimeAdapter):
        """resolve_unknown returns bool."""
        result = await adapter.resolve_unknown("test-attempt", "test_skill", {"result": "data"})
        assert isinstance(result, bool)

    @pytest.mark.asyncio
    async def test_invoke_tool_returns_result(self, adapter: RuntimeAdapter):
        """invoke_tool returns ToolResult."""
        tool_call = ToolCall(tool_name="test_tool", arguments={})
        result = await adapter.invoke_tool(tool_call)
        assert isinstance(result, ToolResult)
        assert result.call_id == tool_call.call_id
        assert isinstance(result.success, bool)

    @pytest.mark.asyncio
    async def test_get_available_tools_returns_list(self, adapter: RuntimeAdapter):
        """get_available_tools returns list of tool specs."""
        tools = await adapter.get_available_tools()
        assert isinstance(tools, list)
        for tool in tools:
            assert "name" in tool
            assert "description" in tool

    @pytest.mark.asyncio
    async def test_health_check_returns_dict(self, adapter: RuntimeAdapter):
        """health_check returns status dict."""
        health = await adapter.health_check()
        assert isinstance(health, dict)
        assert "status" in health

    @pytest.mark.asyncio
    async def test_shutdown_completes(self, adapter: RuntimeAdapter):
        """shutdown completes without error."""
        await adapter.shutdown()
        assert True

    @pytest.mark.asyncio
    async def test_close_completes(self, adapter: RuntimeAdapter):
        """close completes without error."""
        await adapter.close()
        assert True


class TestAdapterRegistry:
    """Tests for AdapterRegistry."""

    @pytest.mark.asyncio
    async def test_register_and_get(self):
        """Registry can register and retrieve adapters."""
        registry = AdapterRegistry()
        adapter = MockRuntimeAdapter()
        registry.register(adapter)
        assert registry.get("mock") is adapter

    @pytest.mark.asyncio
    async def test_list_adapters(self):
        """Registry lists registered adapters."""
        registry = AdapterRegistry()
        adapter = MockRuntimeAdapter()
        registry.register(adapter)
        assert "mock" in registry.list()

    @pytest.mark.asyncio
    async def test_global_registry(self):
        """Global registry works."""
        # Clear global registry
        AdapterRegistry._global_adapters.clear()
        adapter = MockRuntimeAdapter()
        AdapterRegistry.register_global(adapter)
        assert AdapterRegistry.get_global("mock") is adapter
        assert "mock" in AdapterRegistry.list_global()

    @pytest.mark.asyncio
    async def test_initialize_all(self):
        """initialize_all initializes all adapters."""
        AdapterRegistry._global_adapters.clear()
        adapter = MockRuntimeAdapter()
        AdapterRegistry.register_global(adapter)
        await AdapterRegistry.initialize_all({"mock": {"config": "value"}})
        assert adapter._initialized

    @pytest.mark.asyncio
    async def test_shutdown_all(self):
        """shutdown_all shuts down all adapters."""
        AdapterRegistry._global_adapters.clear()
        adapter = MockRuntimeAdapter()
        AdapterRegistry.register_global(adapter)
        await AdapterRegistry.shutdown_all()
        assert len(AdapterRegistry._global_adapters) == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])