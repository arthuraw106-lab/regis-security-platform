"""Tool sandbox runner for isolated skill execution."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import os
import shlex
import sys
import tempfile
import time
import uuid
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Any, AsyncIterator, TYPE_CHECKING

if TYPE_CHECKING:
    from regis.runtime.mcp import MCPToken

from regis.runtime.skills import SkillExecutor, SkillManifest, skill_registry


class SandboxType(StrEnum):
    """Sandbox execution type."""

    LOCAL = "local"
    DOCKER = "docker"
    PROCESS = "process"


@dataclass
class SandboxConfig:
    """Sandbox configuration."""

    sandbox_type: SandboxType = SandboxType.PROCESS
    working_dir: str | None = None
    environment: dict[str, str] = field(default_factory=dict)
    timeout_seconds: int = 300
    memory_limit_mb: int | None = None
    cpu_limit: float | None = None
    network_enabled: bool = False
    allowed_paths: list[str] = field(default_factory=list)
    # MCP token validation
    mcp_secret: str | None = None


@dataclass
class SandboxResult:
    """Result of sandbox execution."""

    success: bool
    output: str = ""
    error: str = ""
    exit_code: int = 0
    duration_ms: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)


class SandboxRunner:
    """Execute skills/tools in isolated sandbox environments."""

    def __init__(self, config: SandboxConfig | None = None):
        self._config = config or SandboxConfig()
        self._active_sandboxes: dict[str, asyncio.subprocess.Process] = {}

    def create_sandbox_id(self) -> str:
        """Generate unique sandbox ID."""
        return f"sandbox-{uuid.uuid4().hex[:12]}"

    def _validate_mcp_token(self, token: "MCPToken", signature: str) -> tuple[bool, str | None]:
        """Validate MCP token signature and expiry."""
        if not self._config.mcp_secret:
            return False, "MCP secret not configured"

        # Verify signature
        expected = hmac.new(
            self._config.mcp_secret.encode(),
            json.dumps(token.to_dict(), sort_keys=True).encode(),
            hashlib.sha256,
        ).hexdigest()

        if not hmac.compare_digest(expected, signature):
            return False, "Invalid token signature"

        # Check expiry
        if time.time() > token.expires_at:
            return False, "Token expired"

        return True, None

    async def execute_skill(
        self,
        skill_name: str,
        params: dict[str, Any],
        context: dict[str, Any],
        sandbox_id: str | None = None,
        mcp_token: "MCPToken | None" = None,
        mcp_signature: str | None = None,
    ) -> SandboxResult:
        """Execute a registered skill in sandbox with optional MCP token validation."""
        # Validate MCP token if provided
        if mcp_token is not None:
            if mcp_signature is None:
                return SandboxResult(
                    success=False,
                    error="MCP token provided but no signature",
                    exit_code=1,
                )
            valid, error = self._validate_mcp_token(mcp_token, mcp_signature)
            if not valid:
                return SandboxResult(
                    success=False,
                    error=f"MCP token validation failed: {error}",
                    exit_code=1,
                )
            # Merge token constraints into context
            context = {**context}
            context["mcp_token"] = {
                "skill_name": mcp_token.skill_name,
                "skill_version": mcp_token.skill_version,
                "allowed_tools": mcp_token.allowed_tools,
                "max_duration_ms": mcp_token.max_duration_ms,
                "max_tokens": mcp_token.max_tokens,
                "budget_usd": mcp_token.budget_usd,
                "scope_hash": mcp_token.scope_hash,
            }
            # Override timeout from token if present
            if mcp_token.max_duration_ms:
                self._config.timeout_seconds = max(1, mcp_token.max_duration_ms // 1000)

        executor = skill_registry.get(skill_name)
        if not executor:
            return SandboxResult(
                success=False,
                error=f"Skill not found: {skill_name}",
                exit_code=1,
            )

        sandbox_id = sandbox_id or self.create_sandbox_id()
        start_time = asyncio.get_event_loop().time()

        try:
            # Validate parameters
            valid, error = await executor.validate_params(params)
            if not valid:
                return SandboxResult(
                    success=False,
                    error=error or "Invalid parameters",
                    exit_code=1,
                )

            # Execute skill
            result = await asyncio.wait_for(
                executor.execute(params, context),
                timeout=self._config.timeout_seconds,
            )

            duration_ms = int((asyncio.get_event_loop().time() - start_time) * 1000)

            if "error" in result:
                return SandboxResult(
                    success=False,
                    error=result["error"],
                    exit_code=1,
                    duration_ms=duration_ms,
                )

            return SandboxResult(
                success=True,
                output=json.dumps(result),
                exit_code=0,
                duration_ms=duration_ms,
            )

        except asyncio.TimeoutError:
            return SandboxResult(
                success=False,
                error=f"Skill execution timed out after {self._config.timeout_seconds}s",
                exit_code=124,
                duration_ms=int((asyncio.get_event_loop().time() - start_time) * 1000),
            )
        except Exception as e:
            return SandboxResult(
                success=False,
                error=f"Skill execution failed: {e}",
                exit_code=1,
                duration_ms=int((asyncio.get_event_loop().time() - start_time) * 1000),
            )

    async def execute_command(
        self,
        command: str | list[str],
        sandbox_id: str | None = None,
        input_data: str | None = None,
    ) -> SandboxResult:
        """Execute a command in the sandbox."""
        sandbox_id = sandbox_id or self.create_sandbox_id()
        start_time = asyncio.get_event_loop().time()

        if isinstance(command, str):
            cmd = shlex.split(command)
        else:
            cmd = command

        # Prepare environment
        env = os.environ.copy()
        env.update(self._config.environment)

        # Set working directory
        cwd = self._config.working_dir or tempfile.gettempdir()

        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=asyncio.subprocess.PIPE if input_data else None,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=cwd,
                env=env,
            )

            self._active_sandboxes[sandbox_id] = process

            stdout, stderr = await asyncio.wait_for(
                process.communicate(input_data.encode() if input_data else None),
                timeout=self._config.timeout_seconds,
            )

            duration_ms = int((asyncio.get_event_loop().time() - start_time) * 1000)

            return SandboxResult(
                success=process.returncode == 0,
                output=stdout.decode() if stdout else "",
                error=stderr.decode() if stderr else "",
                exit_code=process.returncode or 0,
                duration_ms=duration_ms,
            )

        except asyncio.TimeoutError:
            if sandbox_id in self._active_sandboxes:
                self._active_sandboxes[sandbox_id].kill()
            return SandboxResult(
                success=False,
                error=f"Command timed out after {self._config.timeout_seconds}s",
                exit_code=124,
                duration_ms=int((asyncio.get_event_loop().time() - start_time) * 1000),
            )
        except Exception as e:
            return SandboxResult(
                success=False,
                error=f"Command execution failed: {e}",
                exit_code=1,
                duration_ms=int((asyncio.get_event_loop().time() - start_time) * 1000),
            )
        finally:
            self._active_sandboxes.pop(sandbox_id, None)

    async def execute_python(
        self,
        code: str,
        sandbox_id: str | None = None,
        packages: list[str] | None = None,
    ) -> SandboxResult:
        """Execute Python code in sandbox."""
        sandbox_id = sandbox_id or self.create_sandbox_id()

        # Create temporary file
        with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
            f.write(code)
            script_path = f.name

        try:
            # Install packages if requested
            if packages:
                pip_cmd = [sys.executable, "-m", "pip", "install", "-q"] + packages
                await self.execute_command(pip_cmd, sandbox_id=sandbox_id)

            # Execute script
            return await self.execute_command(
                [sys.executable, script_path],
                sandbox_id=sandbox_id,
            )
        finally:
            try:
                Path(script_path).unlink()
            except OSError:
                pass

    async def cancel(self, sandbox_id: str) -> bool:
        """Cancel a running sandbox."""
        process = self._active_sandboxes.get(sandbox_id)
        if process:
            process.kill()
            return True
        return False

    async def close(self) -> None:
        """Clean up all sandboxes."""
        for process in self._active_sandboxes.values():
            process.kill()
        self._active_sandboxes.clear()


# Convenience function for quick execution
async def run_skill(
    skill_name: str,
    params: dict[str, Any],
    context: dict[str, Any] | None = None,
    config: SandboxConfig | None = None,
) -> SandboxResult:
    """Run a skill with default sandbox."""
    runner = SandboxRunner(config)
    try:
        return await runner.execute_skill(skill_name, params, context or {})
    finally:
        await runner.close()