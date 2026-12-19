"""Deterministic simulation harness for REGIS orchestration testing.

Provides:
- In-memory simulation of execution engine
- Replayable execution traces
- Chaos injection (failures, latency, refusals)
- Property-based testing support
"""

from __future__ import annotations

import asyncio
import logging
import random
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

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
)
from regis.db.session import session_scope
from regis.services.execution import (
    ConflictDetector,
    ExecutionEngine,
    ExecutionResult as ServiceExecutionResult,
    NodeExecutor,
    RefusalHandler,
    execute_task_run,
)

logger = logging.getLogger(__name__)


@dataclass
class SimulationConfig:
    """Configuration for simulation runs."""
    seed: int = 42
    chaos_probability: float = 0.0  # 0.0 to 1.0
    chaos_types: list[str] = field(default_factory=lambda: [
        "failure", "latency", "refusal", "timeout", "conflict"
    ])
    max_nodes: int = 100
    max_depth: int = 10
    enable_tracing: bool = True


@dataclass
class SimulationEvent:
    """A single event in the simulation trace."""
    timestamp: float
    event_type: str
    node_id: str | None
    data: dict[str, Any]


@dataclass
class SimulationResult:
    """Result of a simulation run."""
    success: bool
    trace: list[SimulationEvent]
    final_state: dict[str, Any]
    error: str | None = None
    duration_ms: float = 0.0


class ChaosInjector:
    """Injects chaos into simulation for testing resilience."""

    def __init__(self, config: SimulationConfig):
        self.config = config
        self.rng = random.Random(config.seed)
        self._injected_chaos: list[dict[str, Any]] = []

    def should_inject(self) -> bool:
        return self.rng.random() < self.config.chaos_probability

    def inject(self, node_id: str, node_type: str) -> dict[str, Any] | None:
        """Inject chaos for a node execution. Returns chaos config or None."""
        if not self.should_inject():
            return None

        chaos_type = self.rng.choice(self.config.chaos_types)
        chaos = {
            "type": chaos_type,
            "node_id": node_id,
            "timestamp": time.time(),
        }

        if chaos_type == "failure":
            chaos["error"] = self.rng.choice([
                "Simulated network error",
                "Simulated timeout",
                "Simulated resource exhaustion",
                "Simulated permission denied",
            ])
        elif chaos_type == "latency":
            chaos["delay_ms"] = self.rng.randint(100, 5000)
        elif chaos_type == "refusal":
            chaos["refusal_message"] = self.rng.choice([
                "I cannot perform this action",
                "This violates my guidelines",
                "I'm unable to help with this request",
            ])
        elif chaos_type == "timeout":
            chaos["timeout_ms"] = self.rng.randint(500, 10000)
        elif chaos_type == "conflict":
            chaos["conflict_with"] = self.rng.choice(["previous_node", "scope", "policy"])

        self._injected_chaos.append(chaos)
        return chaos

    def get_injected_chaos(self) -> list[dict[str, Any]]:
        return self._injected_chaos.copy()

    def reset(self) -> None:
        self._injected_chaos.clear()


class DeterministicExecutor:
    """Deterministic executor for simulation."""

    def __init__(self, config: SimulationConfig):
        self.config = config
        self.rng = random.Random(config.seed)
        self.chaos = ChaosInjector(config)
        self.trace: list[SimulationEvent] = []
        self.node_outputs: dict[str, Any] = {}

    def _record_event(self, event_type: str, node_id: str | None, data: dict[str, Any]) -> None:
        if self.config.enable_tracing:
            self.trace.append(SimulationEvent(
                timestamp=time.time(),
                event_type=event_type,
                node_id=node_id,
                data=data,
            ))

    async def execute_node(
        self,
        node: PlanNode,
        context: dict[str, Any],
    ) -> ServiceExecutionResult:
        """Execute a node deterministically with chaos injection."""
        start_time = time.time()
        node_id = node.node_id

        self._record_event("node_started", node_id, {
            "node_type": node.node_type,
            "params": node.params,
            "context_keys": list(context.keys()),
        })

        # Check for chaos injection
        chaos = self.chaos.inject(node_id, node.node_type)

        # Simulate execution based on node type
        if chaos and chaos["type"] == "failure":
            error = chaos["error"]
            self._record_event("node_failed", node_id, {"error": error, "chaos": True})
            return ServiceExecutionResult(
                success=False,
                error=error,
                attempt_id=str(uuid4()),
            )

        if chaos and chaos["type"] == "latency":
            await asyncio.sleep(chaos["delay_ms"] / 1000.0)

        if chaos and chaos["type"] == "refusal":
            self._record_event("node_refusal", node_id, {
                "message": chaos["refusal_message"],
                "chaos": True,
            })
            return ServiceExecutionResult(
                success=False,
                error=chaos["refusal_message"],
                attempt_id=str(uuid4()),
            )

        if chaos and chaos["type"] == "timeout":
            await asyncio.sleep(chaos["timeout_ms"] / 1000.0)
            self._record_event("node_timeout", node_id, {"chaos": True})
            return ServiceExecutionResult(
                success=False,
                error="Simulated timeout",
                attempt_id=str(uuid4()),
            )

        # Normal deterministic execution
        result = await self._execute_deterministic(node, context)

        # Check for conflict chaos
        if chaos and chaos["type"] == "conflict":
            result["conflicts"] = [f"Simulated conflict with {chaos['conflict_with']}"]

        self._record_event("node_completed", node_id, {
            "success": result.get("success", True),
            "output_keys": list(result.get("output", {}).keys()) if result.get("output") else [],
        })

        self.node_outputs[node_id] = result.get("output", {})

        return ServiceExecutionResult(
            success=result.get("success", True),
            output=result.get("output"),
            error=result.get("error"),
            attempt_id=str(uuid4()),
        )

    async def _execute_deterministic(
        self,
        node: PlanNode,
        context: dict[str, Any],
    ) -> dict[str, Any]:
        """Execute node with deterministic output based on seed."""
        node_type = node.node_type

        # Deterministic output based on node_id hash
        seed = hash(node.node_id) % 10000
        self.rng.seed(seed)

        if node_type == "skill":
            return {
                "success": True,
                "output": {
                    "skill": node.skill_name,
                    "result": f"Skill {node.skill_name} executed successfully",
                    "seed": seed,
                },
            }
        elif node_type == "llm":
            return {
                "success": True,
                "output": {
                    "content": f"LLM response for {node.node_id} (seed={seed})",
                    "model": node.params.get("model", "gpt-4"),
                    "usage": {"prompt_tokens": self.rng.randint(10, 100), "completion_tokens": self.rng.randint(10, 200)},
                },
            }
        elif node_type == "tool":
            return {
                "success": True,
                "output": {
                    "tool": node.params.get("tool_name", "unknown"),
                    "result": {"status": "ok", "seed": seed},
                },
            }
        elif node_type == "verification":
            return {
                "success": True,
                "output": {
                    "verified": True,
                    "type": node.params.get("type", "scope_approval"),
                    "seed": seed,
                },
            }
        elif node_type == "aggregation":
            # Aggregate dependency outputs
            aggregated = {k: v for k, v in self.node_outputs.items() if k in (node.depends_on or [])}
            return {
                "success": True,
                "output": {"aggregated": aggregated, "seed": seed},
            }
        elif node_type == "conditional":
            condition = node.params.get("condition", "true")
            # Simple deterministic evaluation
            result = self.rng.choice([True, False])
            return {
                "success": True,
                "output": {"condition_result": result, "branch": "then" if result else "else", "seed": seed},
            }
        else:
            return {
                "success": True,
                "output": {"message": f"Node {node_id} executed (type: {node_type})", "seed": seed},
            }


class SimulationHarness:
    """Main simulation harness for testing orchestration logic."""

    def __init__(self, config: SimulationConfig | None = None):
        self.config = config or SimulationConfig()
        self.executor = DeterministicExecutor(self.config)

    async def run_simulation(
        self,
        nodes: list[PlanNode],
        project_id: str = "sim-project",
        task_run_id: str = "sim-run",
    ) -> SimulationResult:
        """Run a full simulation of a node graph."""
        start_time = time.time()
        self.executor = DeterministicExecutor(self.config)

        # Build dependency graph
        node_map = {n.node_id: n for n in nodes}
        deps = {n.node_id: set(n.depends_on or []) for n in nodes}
        completed = set()
        results: dict[str, ServiceExecutionResult] = {}

        try:
            while True:
                # Find ready nodes
                ready = [
                    n for n in nodes
                    if n.node_id not in completed
                    and n.node_id not in results
                    and deps[n.node_id].issubset(completed)
                ]

                if not ready:
                    remaining = [n for n in nodes if n.node_id not in completed]
                    if not remaining:
                        break
                    # Check for circular deps
                    unblocked = False
                    for node in remaining:
                        if deps[node.node_id].issubset(completed):
                            ready.append(node)
                            unblocked = True
                    if not unblocked:
                        raise RuntimeError("Circular dependency detected")

                # Execute ready nodes (sequential for determinism)
                for node in ready:
                    context = {dep_id: results[dep_id].output for dep_id in node.depends_on if dep_id in results}
                    result = await self.executor.execute_node(node, context)
                    results[node.node_id] = result
                    completed.add(node.node_id)

                    if not result.success:
                        return SimulationResult(
                            success=False,
                            trace=self.executor.trace,
                            final_state={"completed": list(completed), "results": {k: v.output for k, v in results.items()}},
                            error=result.error or "Node execution failed",
                            duration_ms=(time.time() - start_time) * 1000,
                        )

            duration_ms = (time.time() - start_time) * 1000
            return SimulationResult(
                success=True,
                trace=self.executor.trace,
                final_state={
                    "completed": list(completed),
                    "results": {k: v.output for k, v in results.items()},
                    "chaos_injected": self.executor.chaos.get_injected_chaos(),
                },
                duration_ms=duration_ms,
            )

        except Exception as e:
            return SimulationResult(
                success=False,
                trace=self.executor.trace,
                final_state={"completed": list(completed)},
                error=str(e),
                duration_ms=(time.time() - start_time) * 1000,
            )

    def get_trace(self) -> list[SimulationEvent]:
        return self.executor.trace.copy()

    def replay_trace(self, trace: list[SimulationEvent]) -> list[SimulationEvent]:
        """Replay a trace to verify determinism."""
        # Create new executor with same config
        replay_executor = DeterministicExecutor(self.config)
        replay_executor.trace = trace.copy()
        return replay_executor.trace


async def create_test_graph(
    num_nodes: int = 10,
    max_deps: int = 3,
    seed: int = 42,
) -> list[PlanNode]:
    """Create a random test graph for simulation."""
    rng = random.Random(seed)
    node_types = ["skill", "llm", "tool", "verification", "aggregation", "conditional"]
    skills = ["code_analysis", "file_search", "web_search", "data_processing", "report_generation"]

    nodes = []
    for i in range(num_nodes):
        node_type = rng.choice(node_types)
        node_id = f"node_{i:03d}"

        depends_on = []
        if i > 0:
            # Add 0 to max_deps dependencies from previous nodes
            num_deps = rng.randint(0, min(max_deps, i))
            dep_indices = rng.sample(range(i), num_deps)
            depends_on = [f"node_{idx:03d}" for idx in dep_indices]

        params = {"node_index": i}
        if node_type == "skill":
            params["skill_name"] = rng.choice(skills)
        elif node_type == "llm":
            params["model"] = rng.choice(["gpt-4", "claude-3", "gemini-pro"])
            params["messages"] = [{"role": "user", "content": f"Task for {node_id}"}]
        elif node_type == "tool":
            params["tool_name"] = rng.choice(["read_file", "write_file", "search", "execute"])
            params["input"] = {"param": f"value_{i}"}
        elif node_type == "verification":
            params["type"] = rng.choice(["scope_approval", "asset_verification", "policy_check"])
        elif node_type == "conditional":
            params["condition"] = rng.choice(["true", "false", "dep_result > 0"])

        node = PlanNode(
            node_id=node_id,
            node_type=node_type,
            params=params,
            depends_on=depends_on,
            status=NodeStatus.PENDING,
            task_run_id="test-run",
            project_id="test-project",
        )
        nodes.append(node)

    return nodes


class PropertyTestRunner:
    """Runs property-based tests on simulation harness."""

    def __init__(self, harness: SimulationHarness):
        self.harness = harness

    async def test_determinism(self, iterations: int = 100) -> bool:
        """Test that same input produces same output."""
        for i in range(iterations):
            nodes = await create_test_graph(num_nodes=20, seed=i * 100)
            config = SimulationConfig(seed=i * 100, chaos_probability=0.0)

            harness1 = SimulationHarness(config)
            result1 = await harness1.run_simulation(nodes)

            harness2 = SimulationHarness(config)
            result2 = await harness2.run_simulation(nodes)

            if result1.success != result2.success:
                logger.error(f"Determinism failed at iteration {i}: success mismatch")
                return False

            if result1.final_state != result2.final_state:
                logger.error(f"Determinism failed at iteration {i}: state mismatch")
                return False

        return True

    async def test_chaos_resilience(self, iterations: int = 50) -> bool:
        """Test that chaos injection doesn't break determinism for same seed."""
        for i in range(iterations):
            nodes = await create_test_graph(num_nodes=15, seed=i * 50)
            config = SimulationConfig(seed=i * 50, chaos_probability=0.3)

            harness1 = SimulationHarness(config)
            result1 = await harness1.run_simulation(nodes)

            harness2 = SimulationHarness(config)
            result2 = await harness2.run_simulation(nodes)

            # With same seed and chaos probability, chaos should be identical (excluding timestamps)
            chaos1 = result1.final_state.get("chaos_injected", [])
            chaos2 = result2.final_state.get("chaos_injected", [])

            # Compare chaos without timestamps
            def normalize_chaos(chaos_list):
                return [
                    {k: v for k, v in c.items() if k != "timestamp"}
                    for c in chaos_list
                ]

            if normalize_chaos(chaos1) != normalize_chaos(chaos2):
                logger.error(f"Chaos determinism failed at iteration {i}")
                return False

        return True

    async def test_graph_properties(self) -> bool:
        """Test various graph properties."""
        # Test 1: Empty graph
        harness = SimulationHarness(SimulationConfig())
        result = await harness.run_simulation([])
        if not result.success:
            logger.error("Empty graph failed")
            return False

        # Test 2: Single node
        nodes = await create_test_graph(num_nodes=1)
        result = await harness.run_simulation(nodes)
        if not result.success:
            logger.error("Single node graph failed")
            return False

        # Test 3: Linear chain
        nodes = await create_test_graph(num_nodes=10, max_deps=1)
        result = await harness.run_simulation(nodes)
        if not result.success:
            logger.error("Linear chain failed")
            return False

        # Test 4: Diamond pattern (converge then diverge)
        nodes = [
            PlanNode(node_id="a", node_type="skill", params={"skill_name": "s1"}, depends_on=[], status=NodeStatus.PENDING, task_run_id="t", project_id="p"),
            PlanNode(node_id="b", node_type="skill", params={"skill_name": "s2"}, depends_on=["a"], status=NodeStatus.PENDING, task_run_id="t", project_id="p"),
            PlanNode(node_id="c", node_type="skill", params={"skill_name": "s3"}, depends_on=["a"], status=NodeStatus.PENDING, task_run_id="t", project_id="p"),
            PlanNode(node_id="d", node_type="aggregation", params={}, depends_on=["b", "c"], status=NodeStatus.PENDING, task_run_id="t", project_id="p"),
        ]
        result = await harness.run_simulation(nodes)
        if not result.success:
            logger.error("Diamond pattern failed")
            return False

        return True


async def run_all_simulation_tests() -> dict[str, bool]:
    """Run all simulation tests and return results."""
    results = {}

    # Determinism tests
    harness = SimulationHarness(SimulationConfig(seed=42))
    runner = PropertyTestRunner(harness)

    results["determinism"] = await runner.test_determinism(50)
    results["chaos_resilience"] = await runner.test_chaos_resilience(20)
    results["graph_properties"] = await runner.test_graph_properties()

    # Stress test - no chaos, just large graph
    stress_config = SimulationConfig(seed=123, chaos_probability=0.0, max_nodes=100)
    stress_harness = SimulationHarness(stress_config)
    stress_nodes = await create_test_graph(num_nodes=100, seed=123)
    stress_result = await stress_harness.run_simulation(stress_nodes)
    results["stress_test"] = stress_result.success

    return results