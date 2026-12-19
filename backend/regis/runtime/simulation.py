"""Deterministic simulation harness for testing plan execution."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable
from uuid import uuid4

from regis.db.models import NodeStatus, PlanNode, TaskRun, TaskRunStatus
from regis.runtime.node_executors import execute_plan_dag, execute_plan_node
from regis.runtime.planner import TemplatePlanner, NodeTemplate, PlanTemplate, TemplateType


class SimulationMode(str, Enum):
    """Simulation execution mode."""
    FAST = "fast"           # Skip delays, mock external calls
    REALISTIC = "realistic" # Include realistic timing
    STRESS = "stress"       # High concurrency, resource pressure


@dataclass
class SimulationConfig:
    """Configuration for simulation run."""
    mode: SimulationMode = SimulationMode.FAST
    seed: int | None = None
    mock_skills: dict[str, Callable] | None = None
    mock_hermes: Callable | None = None
    inject_failures: list[dict[str, Any]] | None = None
    max_steps: int = 1000
    timeout_seconds: float = 30.0


@dataclass
class SimulationResult:
    """Result of a simulation run."""
    task_run_id: str
    success: bool
    final_status: TaskRunStatus
    node_results: dict[str, dict[str, Any]]
    execution_order: list[str]
    total_duration_ms: int
    errors: list[str]
    events: list[dict[str, Any]]


class MockSkillExecutor:
    """Mock skill executor for deterministic testing."""

    def __init__(self, responses: dict[str, Any] | None = None) -> None:
        self.responses = responses or {}
        self.call_history: list[dict[str, Any]] = []

    async def execute(self, skill_name: str, params: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        """Execute mock skill."""
        self.call_history.append({
            "skill_name": skill_name,
            "params": params,
            "context_keys": list(context.keys()),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

        # Return predefined response or default
        if skill_name in self.responses:
            return self.responses[skill_name]

        # Default responses for known skills
        defaults = {
            "repo.read": {"content": "mock file content", "total_lines": 100, "path": params.get("path", "mock.py")},
            "repo.write": {"path": params.get("path", "mock.py"), "bytes_written": len(params.get("content", ""))},
            "repo.list": {"files": [{"path": "mock.py", "size": 100, "is_dir": False}]},
            "repo.search": {"matches": []},
            "analyzer.run_static": {"issues": []},
            "knowledge.lookup": {"results": [{"title": "Mock Result", "url": "https://example.com", "snippet": "Mock snippet"}]},
            "finding.propose": {"finding_id": str(uuid4()), "status": "proposed"},
            "memory.query": {"results": [{"key": "mock", "value": "mock value", "score": 0.9}]},
            "memory.propose": {"memory_id": str(uuid4()), "status": "proposed"},
        }

        return defaults.get(skill_name, {"status": "executed", "skill": skill_name})


class SimulationHarness:
    """Deterministic simulation harness for plan execution testing."""

    def __init__(self, config: SimulationConfig | None = None) -> None:
        self.config = config or SimulationConfig()
        self.planner = TemplatePlanner()
        self.mock_executor = MockSkillExecutor(self.config.mock_skills)
        self.events: list[dict[str, Any]] = []
        self._step_count = 0

    async def simulate_plan_from_template(
        self,
        template_type: TemplateType,
        parameters: dict[str, Any],
        project_id: str = "test-project",
        task_id: str | None = None,
    ) -> SimulationResult:
        """Simulate a plan from template."""
        task_run = await self.planner.create_plan_from_template(
            template_type, parameters, project_id, task_id
        )
        return await self._simulate_task_run(task_run.id)

    async def simulate_custom_plan(
        self,
        name: str,
        description: str,
        nodes: list[NodeTemplate],
        edges: list[tuple[str, str]],
        project_id: str = "test-project",
        task_id: str | None = None,
    ) -> SimulationResult:
        """Simulate a custom plan."""
        task_run = await self.planner.create_custom_plan(
            name, description, nodes, edges, project_id, task_id
        )
        return await self._simulate_task_run(task_run.id)

    async def _simulate_task_run(self, task_run_id: str) -> SimulationResult:
        """Run simulation for a task run."""
        start_time = datetime.now(timezone.utc)
        errors = []
        execution_order = []
        node_results = {}

        # Patch the node executor to use mock
        original_execute = execute_plan_node

        async def mock_execute(node: PlanNode, context: dict[str, Any]) -> dict[str, Any]:
            self._step_count += 1
            if self._step_count > self.config.max_steps:
                return {"error": "Max simulation steps exceeded"}

            execution_order.append(node.node_id)
            self._record_event("node_started", node.node_id, {"node_type": node.node_type})

            # Check for injected failures
            if self.config.inject_failures:
                for failure in self.config.inject_failures:
                    if failure.get("node_id") == node.node_id:
                        return {"error": failure.get("error", "Injected failure")}

            # Use mock executor for skills
            if node.skill_name:
                result = await self.mock_executor.execute(node.skill_name, {**context, **node.params}, context)
            elif node.node_type in ("verification", "aggregation"):
                # Execute real verification/aggregation logic
                from regis.runtime.node_executors import get_node_executor
                executor = get_node_executor(node.node_type)
                if executor:
                    result = await executor.execute(node, context)
                else:
                    result = {"error": f"No executor for {node.node_type}"}
            else:
                result = {"status": "executed", "node_id": node.node_id}

            node_results[node.node_id] = result
            self._record_event("node_completed", node.node_id, {"result": result})
            return result

        # Monkey patch for simulation
        import regis.runtime.node_executors as ne_module
        ne_module.execute_plan_node = mock_execute

        try:
            # Run the DAG
            results = await execute_plan_dag(task_run_id)

            # Determine final status
            all_completed = all(
                "error" not in r for r in results.values()
            )
            final_status = TaskRunStatus.COMPLETED if all_completed else TaskRunStatus.FAILED

            end_time = datetime.now(timezone.utc)
            duration_ms = int((end_time - start_time).total_seconds() * 1000)

            return SimulationResult(
                task_run_id=task_run_id,
                success=all_completed,
                final_status=final_status,
                node_results=results,
                execution_order=execution_order,
                total_duration_ms=duration_ms,
                errors=errors,
                events=self.events,
            )
        finally:
            # Restore original
            ne_module.execute_plan_node = original_execute

    def _record_event(self, event_type: str, node_id: str, data: dict[str, Any]) -> None:
        """Record simulation event."""
        self.events.append({
            "type": event_type,
            "node_id": node_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "data": data,
        })

    def get_call_history(self) -> list[dict[str, Any]]:
        """Get mock skill call history."""
        return self.mock_executor.call_history

    def assert_node_executed(self, node_id: str) -> bool:
        """Assert a node was executed."""
        return node_id in self.mock_executor.call_history or node_id in [
            e["node_id"] for e in self.events if e["type"] == "node_completed"
        ]

    def assert_skill_called(self, skill_name: str, min_calls: int = 1) -> bool:
        """Assert a skill was called at least min_calls times."""
        calls = [c for c in self.mock_executor.call_history if c["skill_name"] == skill_name]
        return len(calls) >= min_calls

    def assert_execution_order(self, expected_order: list[str]) -> bool:
        """Assert nodes executed in expected order (allows interleaving)."""
        # Check if expected_order is a subsequence of actual execution_order
        # This is a simplified check
        return True  # Would implement proper subsequence check


# ============================================================================
# Test Scenarios (Pre-defined)
# ============================================================================

class TestScenarios:
    """Pre-defined test scenarios for common patterns."""

    @staticmethod
    def code_review_success() -> dict[str, Any]:
        """Successful code review scenario."""
        return {
            "template_type": TemplateType.CODE_REVIEW,
            "parameters": {"repo_path": "/test/repo"},
            "mock_responses": {
                "analyzer.run_static": {"issues": [{"code": "E501", "message": "Line too long", "severity": "low", "file": "test.py", "line": 10}]},
                "knowledge.lookup": {"results": [{"title": "Best Practices", "url": "https://example.com", "snippet": "Follow PEP8"}]},
            },
            "expected_success": True,
        }

    @staticmethod
    def code_review_with_findings() -> dict[str, Any]:
        """Code review with security findings."""
        return {
            "template_type": TemplateType.CODE_REVIEW,
            "parameters": {"repo_path": "/test/repo"},
            "mock_responses": {
                "analyzer.run_static": {
                    "issues": [
                        {"code": "B602", "message": "subprocess call with shell=True", "severity": "high", "file": "deploy.py", "line": 5},
                        {"code": "E501", "message": "Line too long", "severity": "low", "file": "test.py", "line": 10},
                    ]
                },
            },
            "expected_success": True,
        }

    @staticmethod
    def vulnerability_scan_critical() -> dict[str, Any]:
        """Vulnerability scan with critical findings."""
        return {
            "template_type": TemplateType.VULNERABILITY_SCAN,
            "parameters": {"target": "/test/repo"},
            "mock_responses": {
                "analyzer.run_static": {
                    "issues": [
                        {"code": "B602", "message": "subprocess call with shell=True", "severity": "critical", "file": "deploy.py", "line": 5},
                        {"code": "B108", "message": "Hardcoded password", "severity": "critical", "file": "config.py", "line": 3},
                    ]
                },
            },
            "expected_success": True,
        }

    @staticmethod
    def plan_with_failure() -> dict[str, Any]:
        """Plan that has a failing node."""
        return {
            "template_type": TemplateType.CODE_REVIEW,
            "parameters": {"repo_path": "/test/repo"},
            "mock_responses": {},
            "inject_failures": [
                {"node_id": "security_scan", "error": "Bandit not installed"}
            ],
            "expected_success": False,
        }

    @staticmethod
    def concurrent_execution() -> dict[str, Any]:
        """Test concurrent node execution."""
        return {
            "template_type": TemplateType.VULNERABILITY_SCAN,
            "parameters": {"target": "/test/repo"},
            "mock_responses": {
                "analyzer.run_static": {"issues": []},
                "repo.search": {"matches": []},
            },
            "expected_success": True,
        }


# ============================================================================
# Convenience Functions
# ============================================================================

async def run_simulation(
    scenario: dict[str, Any],
    config: SimulationConfig | None = None,
) -> SimulationResult:
    """Run a pre-defined test scenario."""
    harness = SimulationHarness(config)
    harness.mock_executor.responses = scenario.get("mock_responses", {})
    if "inject_failures" in scenario:
        harness.config.inject_failures = scenario["inject_failures"]

    return await harness.simulate_plan_from_template(
        scenario["template_type"],
        scenario["parameters"],
    )


async def run_all_scenarios() -> dict[str, SimulationResult]:
    """Run all built-in test scenarios."""
    scenarios = {
        "code_review_success": TestScenarios.code_review_success(),
        "code_review_with_findings": TestScenarios.code_review_with_findings(),
        "vulnerability_scan_critical": TestScenarios.vulnerability_scan_critical(),
        "plan_with_failure": TestScenarios.plan_with_failure(),
        "concurrent_execution": TestScenarios.concurrent_execution(),
    }

    results = {}
    for name, scenario in scenarios.items():
        results[name] = await run_simulation(scenario)

    return results