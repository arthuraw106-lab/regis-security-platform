"""Runtime Adapter interface for LLM execution environments (P3-2).

This module defines the contract that all runtime adapters must implement
to integrate with REGIS task execution engine.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum, StrEnum
from typing import Any, AsyncIterator, Callable, Optional
from uuid import UUID


class RuntimeStatus(StrEnum):
    """Runtime execution status."""

    STARTING = "starting"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    WAITING_APPROVAL = "waiting_approval"


# ============================================================================
# P3-2 Extended Types for Task Graph Execution
# ============================================================================

class AttemptStatus(str, Enum):
    """Status of a task attempt."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    NEEDS_APPROVAL = "needs_approval"


class NodeType(str, Enum):
    """Type of execution node."""
    PLAN = "plan"
    TOOL_CALL = "tool_call"
    APPROVAL = "approval"
    VERIFICATION = "verification"
    AGGREGATION = "aggregation"
    CONDITIONAL = "conditional"
    LOOP = "loop"
    PARALLEL = "parallel"


@dataclass
class ToolCall:
    """A tool call request."""
    tool_name: str
    arguments: dict[str, Any]
    call_id: str = field(default_factory=lambda: str(UUID(int=0)))
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ToolResult:
    """Result of a tool call."""
    call_id: str
    success: bool
    result: Any = None
    error: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    started_at: datetime | None = None
    completed_at: datetime | None = None


@dataclass
class NodeExecution:
    """Represents a node execution in the task graph."""
    node_id: str
    node_type: NodeType
    status: AttemptStatus
    input_data: dict[str, Any] = field(default_factory=dict)
    output_data: dict[str, Any] = field(default_factory=dict)
    tool_calls: list[ToolCall] = field(default_factory=list)
    tool_results: list[ToolResult] = field(default_factory=list)
    error: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class AttemptContext:
    """Context for a task attempt execution."""
    attempt_id: str
    task_run_id: str
    project_id: str
    user_id: str
    task_definition: dict[str, Any]
    input_data: dict[str, Any]
    config: dict[str, Any] = field(default_factory=dict)
    secrets: dict[str, str] = field(default_factory=dict)
    attempt_token: str | None = None
    mcp_token: str | None = None


@dataclass
class AttemptResult:
    """Result of a task attempt."""
    attempt_id: str
    status: AttemptStatus
    output: dict[str, Any] = field(default_factory=dict)
    nodes_executed: list[NodeExecution] = field(default_factory=list)
    total_tokens: int = 0
    total_cost_usd: float = 0.0
    error: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None


@dataclass
class ApprovalRequest:
    """Request for human approval."""
    approval_id: str
    node_id: str
    title: str
    description: str
    payload: dict[str, Any]
    options: list[dict[str, Any]] = field(default_factory=list)
    required_approvers: int = 1
    timeout_seconds: int = 3600


@dataclass
class ApprovalResponse:
    """Response to an approval request."""
    approval_id: str
    approved: bool
    approver_id: str
    comment: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class RuntimeCapabilities:
    """Capabilities supported by the runtime."""

    streaming: bool = True
    tools: bool = True
    approval: bool = False
    cancellation: bool = True
    skill_execution: bool = False
    memory: bool = False
    max_context_tokens: int | None = None
    supported_models: list[str] | None = None


@dataclass
class StartRequest:
    """Request to start a runtime execution."""

    model: str
    messages: list[dict[str, Any]]
    tools: list[dict[str, Any]] | None = None
    skills: list[str] | None = None
    metadata: dict[str, Any] | None = None
    approval_policy: str | None = None
    max_tokens: int | None = None
    temperature: float | None = None
    stream: bool = True


@dataclass
class StartResponse:
    """Response from starting a runtime execution."""

    attempt_id: str
    status: RuntimeStatus
    capabilities: RuntimeCapabilities


@dataclass
class StreamChunk:
    """A chunk from a streaming response."""

    type: str  # content, tool_call, tool_result, skill_start, skill_end, approval_request, status
    content: str | None = None
    tool_call: dict[str, Any] | None = None
    tool_result: dict[str, Any] | None = None
    skill_name: str | None = None
    skill_input: dict[str, Any] | None = None
    skill_output: dict[str, Any] | None = None
    approval_request: dict[str, Any] | None = None
    status: RuntimeStatus | None = None
    error: str | None = None
    metadata: dict[str, Any] | None = None


@dataclass
class ApprovalResolution:
    """Resolution for an approval request."""

    request_id: str
    approved: bool
    reason: str | None = None
    modified_params: dict[str, Any] | None = None


@dataclass
class ChatMessage:
    """Chat message for completion requests."""
    role: str
    content: str | None = None
    tool_calls: list[dict[str, Any]] | None = None
    tool_call_id: str | None = None
    name: str | None = None


@dataclass
class ChatCompletionResponse:
    """Response from chat completion."""
    content: str
    model: str
    usage: dict[str, Any] | None = None
    tool_calls: list[dict[str, Any]] | None = None
    finish_reason: str | None = None


# ============================================================================
# RuntimeAdapter Interface (Extended)
# ============================================================================

class RuntimeAdapter(ABC):
    """Abstract interface for LLM runtime adapters."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique identifier for this adapter."""
        ...

    @property
    @abstractmethod
    def adapter_name(self) -> str:
        """Unique name of this adapter (alias for name)."""
        ...

    @property
    @abstractmethod
    def supported_node_types(self) -> list[NodeType]:
        """List of node types this adapter supports."""
        ...

    @property
    @abstractmethod
    def capabilities(self) -> RuntimeCapabilities:
        """Capabilities supported by this runtime."""
        ...

    @abstractmethod
    async def initialize(self, config: dict[str, Any]) -> None:
        """Initialize the adapter with configuration."""
        ...

    @abstractmethod
    async def start(self, request: StartRequest) -> StartResponse:
        """Start a new execution attempt."""
        ...

    @abstractmethod
    async def stream(self, attempt_id: str) -> AsyncIterator[StreamChunk]:
        """Stream execution output."""
        ...

    @abstractmethod
    async def execute_attempt(
        self,
        context: AttemptContext,
        progress_callback: callable | None = None,
    ) -> AttemptResult:
        """Execute a task attempt.

        Args:
            context: Attempt context with task definition and input
            progress_callback: Optional callback for progress updates

        Returns:
            AttemptResult with execution outcome
        """
        ...

    @abstractmethod
    async def status(self, attempt_id: str) -> RuntimeStatus:
        """Get current execution status."""
        ...

    @abstractmethod
    async def cancel(self, attempt_id: str) -> bool:
        """Cancel a running execution."""
        ...

    @abstractmethod
    async def cancel_attempt(self, attempt_id: str) -> bool:
        """Cancel a running attempt (alias for cancel)."""
        ...

    @abstractmethod
    async def resolve_approval(self, attempt_id: str, resolution: ApprovalResolution) -> bool:
        """Resolve an approval request."""
        ...

    @abstractmethod
    async def request_approval(self, request: ApprovalRequest) -> ApprovalResponse:
        """Request human approval for a node.

        This blocks until approval is granted or denied.
        """
        ...

    @abstractmethod
    async def resolve_unknown(self, attempt_id: str, skill_name: str, result: dict[str, Any]) -> bool:
        """Provide result for unknown skill/tool."""
        ...

    @abstractmethod
    async def invoke_tool(
        self,
        tool_call: ToolCall,
        attempt_token: str | None = None,
        mcp_token: str | None = None,
    ) -> ToolResult:
        """Invoke a tool with the given call parameters.

        Args:
            tool_call: Tool to invoke
            attempt_token: Per-attempt token for Gateway auth
            mcp_token: Per-attempt token for MCP auth

        Returns:
            ToolResult with execution outcome
        """
        ...

    @abstractmethod
    async def chat_completion(
        self,
        model: str,
        messages: list["ChatMessage"],
        temperature: float | None = None,
        top_p: float | None = None,
        max_tokens: int | None = None,
        tools: list[dict[str, Any]] | None = None,
        tool_choice: str | dict[str, Any] | None = None,
        stream: bool = False,
    ) -> "ChatCompletionResponse":
        """Execute a chat completion request.

        Args:
            model: Model identifier
            messages: List of chat messages
            temperature: Sampling temperature
            top_p: Top-p sampling
            max_tokens: Maximum tokens to generate
            tools: Available tools
            tool_choice: Tool selection strategy
            stream: Whether to stream the response

        Returns:
            ChatCompletionResponse with the completion
        """
        ...

    @abstractmethod
    async def get_available_tools(self) -> list[dict[str, Any]]:
        """Get list of available tools from this runtime."""
        ...

    @abstractmethod
    async def health_check(self) -> dict[str, Any]:
        """Health check for the adapter.

        Returns:
            Dict with status and details
        """
        ...

    @abstractmethod
    async def close(self) -> None:
        """Clean up resources."""
        ...

    @abstractmethod
    async def shutdown(self) -> None:
        """Graceful shutdown of the adapter (alias for close)."""
        ...


# ============================================================================
# Adapter Registry
# ============================================================================

class AdapterRegistry:
    """Registry for runtime adapters."""

    def __init__(self) -> None:
        self._adapters: dict[str, RuntimeAdapter] = {}

    def register(self, adapter: RuntimeAdapter) -> None:
        """Register an adapter."""
        self._adapters[adapter.name] = adapter

    def get(self, name: str) -> RuntimeAdapter | None:
        """Get an adapter by name."""
        return self._adapters.get(name)

    def list(self) -> list[str]:
        """List registered adapter names."""
        return list(self._adapters.keys())

    async def close_all(self) -> None:
        """Close all adapters."""
        for adapter in self._adapters.values():
            await adapter.close()
        self._adapters.clear()

    # Class methods for global registry
    _global_adapters: dict[str, RuntimeAdapter] = {}

    @classmethod
    def register_global(cls, adapter: RuntimeAdapter) -> None:
        """Register an adapter globally."""
        cls._global_adapters[adapter.name] = adapter

    @classmethod
    def get_global(cls, name: str) -> RuntimeAdapter | None:
        """Get adapter by name globally."""
        return cls._global_adapters.get(name)

    @classmethod
    def list_global(cls) -> list[str]:
        """List registered adapter names globally."""
        return list(cls._global_adapters.keys())

    @classmethod
    async def initialize_all(cls, configs: dict[str, dict[str, Any]]) -> None:
        """Initialize all registered adapters globally."""
        for name, adapter in cls._global_adapters.items():
            config = configs.get(name, {})
            await adapter.initialize(config)

    @classmethod
    async def shutdown_all(cls) -> None:
        """Shutdown all registered adapters globally."""
        for adapter in cls._global_adapters.values():
            await adapter.shutdown()
        cls._global_adapters.clear()


# Global registry instance
adapter_registry = AdapterRegistry()