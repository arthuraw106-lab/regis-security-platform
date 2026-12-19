"""REGIS MCP Server with 10-step enforcement chain."""

from __future__ import annotations

import hashlib
import hmac
import json
import time
import uuid
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Awaitable, Callable

from regis.db.session import session_scope
from regis.db.models import Skill, SkillStatus, ToolInvocation, ToolInvocationStatus
from regis.runtime.sandbox import SandboxConfig, SandboxRunner


class EnforcementStep(StrEnum):
    """MCP enforcement chain steps."""

    SCOPE_VALIDATION = "scope_validation"
    TOOL_ALLOWLIST = "tool_allowlist"
    PARAMETER_VALIDATION = "parameter_validation"
    APPROVAL_CHECK = "approval_check"
    RATE_LIMIT = "rate_limit"
    BUDGET_CHECK = "budget_check"
    SANDBOX_ASSIGNMENT = "sandbox_assignment"
    EXECUTION = "execution"
    RESULT_VALIDATION = "result_validation"
    AUDIT_LOGGING = "audit_logging"


@dataclass
class MCPToken:
    """MCP execution token with embedded constraints."""

    token_id: str
    project_id: str
    attempt_id: str
    skill_name: str
    skill_version: str
    scope_hash: str
    allowed_tools: list[str]
    max_duration_ms: int
    max_tokens: int
    budget_usd: float
    sandbox_id: str | None
    issued_at: float = field(default_factory=time.time)
    expires_at: float = field(default_factory=lambda: time.time() + 3600)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "token_id": self.token_id,
            "project_id": self.project_id,
            "attempt_id": self.attempt_id,
            "skill_name": self.skill_name,
            "skill_version": self.skill_version,
            "scope_hash": self.scope_hash,
            "allowed_tools": self.allowed_tools,
            "max_duration_ms": self.max_duration_ms,
            "max_tokens": self.max_tokens,
            "budget_usd": self.budget_usd,
            "sandbox_id": self.sandbox_id,
            "issued_at": self.issued_at,
            "expires_at": self.expires_at,
            "metadata": self.metadata,
        }

    def sign(self, secret: str) -> str:
        """Create HMAC signature for token verification."""
        data = json.dumps(self.to_dict(), sort_keys=True)
        return hmac.new(secret.encode(), data.encode(), hashlib.sha256).hexdigest()

    @classmethod
    def verify(cls, token_dict: dict[str, Any], signature: str, secret: str) -> bool:
        """Verify token signature."""
        expected = hmac.new(
            secret.encode(),
            json.dumps(token_dict, sort_keys=True).encode(),
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(expected, signature)


@dataclass
class EnforcementContext:
    """Context passed through the enforcement chain."""

    token: MCPToken
    input_params: dict[str, Any]
    skill: Skill | None = None
    project_settings: dict[str, Any] = field(default_factory=dict)
    approval_request_id: str | None = None
    sandbox: Any = None
    result: dict[str, Any] | None = None
    error: str | None = None
    step_results: dict[str, Any] = field(default_factory=dict)
    skipped_steps: list[str] = field(default_factory=list)
    execution_duration_ms: int = 0


class EnforcementResult:
    """Result of an enforcement step."""

    def __init__(
        self,
        success: bool,
        step: EnforcementStep,
        data: dict[str, Any] | None = None,
        error: str | None = None,
        skip_remaining: bool = False,
    ):
        self.success = success
        self.step = step
        self.data = data or {}
        self.error = error
        self.skip_remaining = skip_remaining

    @classmethod
    def ok(cls, step: EnforcementStep, data: dict[str, Any] | None = None) -> EnforcementResult:
        return cls(True, step, data)

    @classmethod
    def fail(cls, step: EnforcementStep, error: str, skip_remaining: bool = True) -> EnforcementResult:
        return cls(False, step, error=error, skip_remaining=skip_remaining)


class EnforcementChain:
    """10-step MCP enforcement chain."""

    def __init__(self, secret: str, sandbox_config: SandboxConfig | None = None):
        self._secret = secret
        self._sandbox_config = sandbox_config or SandboxConfig(mcp_secret=secret)
        self._sandbox_runner = SandboxRunner(self._sandbox_config)
        self._steps: list[Callable[[EnforcementContext], Awaitable[EnforcementResult]]] = [
            self._scope_validation,
            self._tool_allowlist,
            self._parameter_validation,
            self._approval_check,
            self._rate_limit,
            self._budget_check,
            self._sandbox_assignment,
            self._execution,
            self._result_validation,
            self._audit_logging,
        ]

    async def execute(self, context: EnforcementContext) -> EnforcementResult:
        """Execute the full enforcement chain."""
        step_names = [
            (EnforcementStep.SCOPE_VALIDATION, self._scope_validation),
            (EnforcementStep.TOOL_ALLOWLIST, self._tool_allowlist),
            (EnforcementStep.PARAMETER_VALIDATION, self._parameter_validation),
            (EnforcementStep.APPROVAL_CHECK, self._approval_check),
            (EnforcementStep.RATE_LIMIT, self._rate_limit),
            (EnforcementStep.BUDGET_CHECK, self._budget_check),
            (EnforcementStep.SANDBOX_ASSIGNMENT, self._sandbox_assignment),
            (EnforcementStep.EXECUTION, self._execution),
            (EnforcementStep.RESULT_VALIDATION, self._result_validation),
            (EnforcementStep.AUDIT_LOGGING, self._audit_logging),
        ]
        
        for step, step_fn in step_names:
            result = await step_fn(context)
            context.step_results[step.value] = {
                "success": result.success,
                "data": result.data,
                "error": result.error,
            }

            if not result.success:
                context.error = result.error
                return EnforcementResult.fail(
                    step,
                    result.error or "Enforcement failed",
                )

            if result.skip_remaining:
                break

        return EnforcementResult.ok(EnforcementStep.AUDIT_LOGGING, {"status": "completed"})

    async def _scope_validation(self, ctx: EnforcementContext) -> EnforcementResult:
        """Step 1: Validate skill is within approved project scope."""
        if not ctx.skill:
            return EnforcementResult.fail(
                EnforcementStep.SCOPE_VALIDATION,
                f"Skill {ctx.token.skill_name} v{ctx.token.skill_version} not found",
            )

        if ctx.skill.status != SkillStatus.APPROVED:
            return EnforcementResult.fail(
                EnforcementStep.SCOPE_VALIDATION,
                f"Skill not approved (status: {ctx.skill.status})",
            )

        # Verify scope hash matches
        scope_def = ctx.skill.scope_definition or {}
        computed_hash = hashlib.sha256(
            json.dumps(scope_def, sort_keys=True).encode()
        ).hexdigest()
        if computed_hash != ctx.token.scope_hash:
            return EnforcementResult.fail(
                EnforcementStep.SCOPE_VALIDATION,
                "Scope hash mismatch - skill definition may have changed",
            )

        return EnforcementResult.ok(EnforcementStep.SCOPE_VALIDATION)

    async def _tool_allowlist(self, ctx: EnforcementContext) -> EnforcementResult:
        """Step 2: Verify all requested tools are in allowlist."""
        requested_tools = ctx.input_params.get("tools", [])
        if not requested_tools:
            return EnforcementResult.ok(EnforcementStep.TOOL_ALLOWLIST)

        allowed = set(ctx.token.allowed_tools)
        for tool in requested_tools:
            tool_name = tool.get("name") if isinstance(tool, dict) else str(tool)
            if tool_name not in allowed:
                return EnforcementResult.fail(
                    EnforcementStep.TOOL_ALLOWLIST,
                    f"Tool '{tool_name}' not in allowlist",
                )

        return EnforcementResult.ok(EnforcementStep.TOOL_ALLOWLIST)

    async def _parameter_validation(self, ctx: EnforcementContext) -> EnforcementResult:
        """Step 3: Validate input parameters against skill manifest."""
        if not ctx.skill or not ctx.skill.manifest:
            return EnforcementResult.ok(EnforcementStep.PARAMETER_VALIDATION)

        schema = ctx.skill.manifest.get("parameters", {})
        if not schema:
            return EnforcementResult.ok(EnforcementStep.PARAMETER_VALIDATION)

        # Basic schema validation (simplified - could use jsonschema)
        required = schema.get("required", [])
        properties = schema.get("properties", {})

        for field_name in required:
            if field_name not in ctx.input_params:
                return EnforcementResult.fail(
                    EnforcementStep.PARAMETER_VALIDATION,
                    f"Missing required parameter: {field_name}",
                )

        return EnforcementResult.ok(EnforcementStep.PARAMETER_VALIDATION)

    async def _approval_check(self, ctx: EnforcementContext) -> EnforcementResult:
        """Step 4: Check if approval is required and granted."""
        # Check if this action requires approval
        requires_approval = ctx.skill.manifest.get("requires_approval", False) if ctx.skill else False
        if not requires_approval:
            return EnforcementResult.ok(EnforcementStep.APPROVAL_CHECK)

        # In practice, would check approval_requests table
        # For now, assume approval is handled externally
        if not ctx.approval_request_id:
            return EnforcementResult.fail(
                EnforcementStep.APPROVAL_CHECK,
                "Approval required but no approval request ID provided",
            )

        # Would verify approval status here
        return EnforcementResult.ok(EnforcementStep.APPROVAL_CHECK)

    async def _rate_limit(self, ctx: EnforcementContext) -> EnforcementResult:
        """Step 5: Check rate limits for project/skill."""
        # In practice, would check Redis rate limit counters
        return EnforcementResult.ok(EnforcementStep.RATE_LIMIT)

    async def _budget_check(self, ctx: EnforcementContext) -> EnforcementResult:
        """Step 6: Verify budget not exceeded."""
        # In practice, would check project budget usage
        return EnforcementResult.ok(EnforcementStep.BUDGET_CHECK)

    async def _sandbox_assignment(self, ctx: EnforcementContext) -> EnforcementResult:
        """Step 7: Assign execution sandbox."""
        # In practice, would provision/assign sandbox
        ctx.sandbox = {"id": ctx.token.sandbox_id or f"sandbox-{uuid.uuid4().hex[:8]}"}
        return EnforcementResult.ok(
            EnforcementStep.SANDBOX_ASSIGNMENT,
            {"sandbox_id": ctx.sandbox["id"]},
        )

    async def _execution(self, ctx: EnforcementContext) -> EnforcementResult:
        """Step 8: Execute the skill/tool using sandbox runner with MCP token."""
        # Execute the skill via sandbox runner with MCP token validation
        sandbox_result = await self._sandbox_runner.execute_skill(
            skill_name=ctx.token.skill_name,
            params=ctx.input_params,
            context={
                "attempt_id": ctx.token.attempt_id,
                "project_id": ctx.token.project_id,
                "sandbox_id": ctx.sandbox.get("id") if ctx.sandbox else None,
            },
            sandbox_id=ctx.sandbox.get("id") if ctx.sandbox else None,
            mcp_token=ctx.token,
            mcp_signature=ctx.token.sign(self._secret),
        )

        # Record execution timing for audit
        ctx.execution_duration_ms = sandbox_result.duration_ms

        if not sandbox_result.success:
            ctx.error = sandbox_result.error
            return EnforcementResult.fail(
                EnforcementStep.EXECUTION,
                sandbox_result.error or "Skill execution failed",
            )

        ctx.result = {
            "status": "completed",
            "output": json.loads(sandbox_result.output) if sandbox_result.output else {},
        }
        return EnforcementResult.ok(
            EnforcementStep.EXECUTION,
            {"result": ctx.result, "duration_ms": sandbox_result.duration_ms},
        )

    async def _result_validation(self, ctx: EnforcementContext) -> EnforcementResult:
        """Step 9: Validate execution result."""
        if not ctx.result:
            return EnforcementResult.fail(
                EnforcementStep.RESULT_VALIDATION,
                "No result produced",
            )

        # Could validate against skill's return schema
        return EnforcementResult.ok(EnforcementStep.RESULT_VALIDATION)

    async def _audit_logging(self, ctx: EnforcementContext) -> EnforcementResult:
        """Step 10: Log execution to audit trail."""
        # Create tool_invocation record
        async with session_scope() as session:
            invocation = ToolInvocation(
                project_id=ctx.token.project_id,
                task_run_id=ctx.token.attempt_id,
                attempt_id=ctx.token.attempt_id,
                skill_id=ctx.skill.id if ctx.skill else None,
                skill_name=ctx.token.skill_name,
                skill_version=ctx.token.skill_version,
                input_params=ctx.input_params,
                output_result=ctx.result,
                error=ctx.error,
                status=ToolInvocationStatus.COMPLETED if not ctx.error else ToolInvocationStatus.FAILED,
                started_at=None,  # Would be set from execution start
                completed_at=None,
                duration_ms=ctx.execution_duration_ms or None,
                executor=ctx.sandbox.get("id") if ctx.sandbox else "unknown",
                sandbox_id=ctx.sandbox.get("id") if ctx.sandbox else None,
                mcp_token_id=ctx.token.token_id,
            )
            session.add(invocation)
            await session.commit()

        return EnforcementResult.ok(
            EnforcementStep.AUDIT_LOGGING,
            {"invocation_id": str(invocation.id)},
        )


class MCPServer:
    """MCP Server for skill execution with enforcement."""

    def __init__(self, secret: str | None = None, sandbox_config: SandboxConfig | None = None):
        self._secret = secret or "dev-secret-change-in-production"
        self._chain = EnforcementChain(self._secret, sandbox_config)

    def create_token(
        self,
        project_id: str,
        attempt_id: str,
        skill_name: str,
        skill_version: str,
        scope_definition: dict[str, Any],
        allowed_tools: list[str],
        max_duration_ms: int = 300000,
        max_tokens: int = 4096,
        budget_usd: float = 1.0,
        sandbox_id: str | None = None,
    ) -> MCPToken:
        """Create a new MCP token for skill execution."""
        scope_hash = hashlib.sha256(
            json.dumps(scope_definition, sort_keys=True).encode()
        ).hexdigest()

        return MCPToken(
            token_id=str(uuid.uuid4()),
            project_id=project_id,
            attempt_id=attempt_id,
            skill_name=skill_name,
            skill_version=skill_version,
            scope_hash=scope_hash,
            allowed_tools=allowed_tools,
            max_duration_ms=max_duration_ms,
            max_tokens=max_tokens,
            budget_usd=budget_usd,
            sandbox_id=sandbox_id,
        )

    async def execute_skill(
        self,
        token: MCPToken,
        input_params: dict[str, Any],
        skill: Skill | None = None,
        project_settings: dict[str, Any] | None = None,
        approval_request_id: str | None = None,
    ) -> dict[str, Any]:
        """Execute a skill through the enforcement chain."""
        context = EnforcementContext(
            token=token,
            input_params=input_params,
            skill=skill,
            project_settings=project_settings or {},
            approval_request_id=approval_request_id,
        )

        result = await self._chain.execute(context)

        return {
            "success": result.success,
            "result": context.result,
            "error": context.error,
            "step_results": context.step_results,
            "token_id": token.token_id,
        }

    def verify_token(self, token_dict: dict[str, Any], signature: str) -> bool:
        """Verify an MCP token signature."""
        return MCPToken.verify(token_dict, signature, self._secret)


# Global MCP server instance
_mcp_server: MCPServer | None = None


def get_mcp_server() -> MCPServer:
    """Get or create the global MCP server instance."""
    global _mcp_server
    if _mcp_server is None:
        _mcp_server = MCPServer()
    return _mcp_server