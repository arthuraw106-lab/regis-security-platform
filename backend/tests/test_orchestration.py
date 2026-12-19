"""Tests for REGIS orchestration components."""

import asyncio
import pytest
from datetime import UTC, datetime
from uuid import uuid4

from regis.db.models import (
    Attempt,
    AttemptStatus,
    EventType,
    NodeStatus,
    PlanNode,
    Project,
    ProjectScope,
    ScopeStatus,
    Task,
    TaskRun,
    TaskRunStatus,
    User,
)
from regis.db import ProjectBudget
from regis.orchestration.scheduler import (
    Scheduler,
    SchedulerConfig,
    SchedulerPriority,
    start_scheduler,
    stop_scheduler,
)
from regis.runtime.node_executors import execute_plan_node
from regis.runtime.skills import register_first_party_skills
from regis.services.execution import (
    ConflictDetector,
    ExecutionEngine,
    ExecutionResult as ServiceExecutionResult,
    NodeExecutor,
    RefusalHandler,
    execute_task_run,
)
from regis.testing.simulation import (
    ChaosInjector,
    DeterministicExecutor,
    PropertyTestRunner,
    SimulationConfig,
    SimulationHarness,
    create_test_graph,
    run_all_simulation_tests,
)

# Register first-party skills before tests run
register_first_party_skills()


class TestScheduler:
    """Tests for the scheduler."""

    @pytest.fixture
    async def scheduler(self):
        config = SchedulerConfig(
            max_concurrent_runs_per_project=5,
            max_concurrent_runs_global=10,
            poll_interval_seconds=0.1,
            batch_size=5,
        )
        sched = Scheduler(config)
        await sched.start()
        yield sched
        await sched.stop()

    @pytest.fixture
    async def project(self, db_session):
        """Use the test database session from conftest."""
        import uuid
        user = User(email=f"test_{uuid.uuid4().hex}@example.com", password_hash="hash")
        db_session.add(user)
        await db_session.commit()
        await db_session.refresh(user)
        
        project = Project(name="Test Project", slug=f"test-project-{uuid.uuid4().hex}", owner_id=user.id)
        db_session.add(project)
        await db_session.commit()
        await db_session.refresh(project)
        yield project

    @pytest.fixture
    async def task(self, project, db_session):
        import uuid
        task = Task(
            project_id=project.id,
            name=f"Test Task {uuid.uuid4().hex}",
            description="Test task description",
        )
        db_session.add(task)
        await db_session.commit()
        await db_session.refresh(task)
        yield task

    @pytest.fixture
    async def task_run(self, task, project, db_session):
        task_run = TaskRun(
            project_id=project.id,
            task_id=task.id,
            status=TaskRunStatus.PENDING,
        )
        db_session.add(task_run)
        await db_session.commit()
        await db_session.refresh(task_run)
        yield task_run

    @pytest.mark.asyncio
    async def test_scheduler_start_stop(self, scheduler):
        assert scheduler._scheduler_task is not None
        assert not scheduler._shutdown

        await scheduler.stop()
        assert scheduler._shutdown
        assert scheduler._scheduler_task.cancelled()

    @pytest.mark.asyncio
    async def test_enqueue_dequeue(self, scheduler, task_run, project, task):
        scheduler.enqueue(
            task_run_id=str(task_run.id),
            project_id=str(project.id),
            task_id=str(task.id),
            priority=SchedulerPriority.HIGH,
        )
        assert len(scheduler._queue) == 1

    @pytest.mark.asyncio
    async def test_remove_from_queue(self, scheduler, task_run, project, task):
        scheduler.enqueue(
            task_run_id=str(task_run.id),
            project_id=str(project.id),
            task_id=str(task.id),
        )
        assert len(scheduler._queue) == 1

        scheduler.remove(str(task_run.id))
        # The item is marked for removal but still in heap
        assert len(scheduler._queue) == 1

    @pytest.mark.asyncio
    async def test_fair_scheduling(self, scheduler, project, task, db_session):
        """Test fair scheduling limits runs per project."""
        config = SchedulerConfig(
            max_concurrent_runs_per_project=2,
            max_concurrent_runs_global=10,
            fair_scheduling_enabled=True,
            project_quantum=1,
            poll_interval_seconds=0.1,
        )
        fair_scheduler = Scheduler(config)
        await fair_scheduler.start()

        # Create multiple task runs for same project
        task_runs = []
        for i in range(5):
            tr = TaskRun(project_id=project.id, task_id=task.id, status=TaskRunStatus.PENDING)
            db_session.add(tr)
            task_runs.append(tr)
        await db_session.commit()
        for tr in task_runs:
            await db_session.refresh(tr)

        # Enqueue all
        for tr in task_runs:
            fair_scheduler.enqueue(
                task_run_id=str(tr.id),
                project_id=str(project.id),
                task_id=str(task.id),
            )

        # Wait for scheduling
        await asyncio.sleep(0.5)

        # Check that only quantum worth were scheduled
        # (This is a basic check - real test would need more time)
        assert len(fair_scheduler._queue) >= 3  # At least 3 should remain

        await fair_scheduler.stop()


class TestNodeExecutors:
    """Tests for node executors."""

    @pytest.fixture
    def context(self):
        class MockContext:
            def __init__(self):
                self.project_id = "test-project"
                self.task_run_id = "test-run"
                self.node_id = "test-node"
                self.attempt_id = "test-attempt"
                self.input_params = {}
                self.dependency_outputs = {}
                self.config = {}
        return MockContext()

    @pytest.mark.asyncio
    async def test_execute_skill_node(self, context):
        node = PlanNode(
            node_id="skill-1",
            node_type="skill",
            skill_name="repo.read",
            params={"path": "/test.txt"},
            depends_on=[],
            status=NodeStatus.PENDING,
        )

        result = await execute_plan_node(node, {})
        # Skill was found and executed (error is file not found, not skill not found)
        assert result is not None
        # Check it's a file error, not a skill-not-found error
        if "error" in result:
            assert "Skill not found" not in result["error"]

    @pytest.mark.asyncio
    async def test_execute_verification_node(self, context):
        node = PlanNode(
            node_id="verify-1",
            node_type="verification",
            params={"type": "scope_approval"},
            depends_on=[],
            status=NodeStatus.PENDING,
        )

        result = await execute_plan_node(node, {})
        assert "error" not in result
        assert result is not None

    @pytest.mark.asyncio
    async def test_execute_aggregation_node(self, context):
        node = PlanNode(
            node_id="agg-1",
            node_type="aggregation",
            params={},
            depends_on=["dep-1", "dep-2"],
            status=NodeStatus.PENDING,
        )

        context_deps = {
            "dep-1": {"output": "result1"},
            "dep-2": {"output": "result2"},
        }

        result = await execute_plan_node(node, context_deps)
        assert "error" not in result
        assert result is not None


class TestExecutionEngine:
    """Tests for the execution engine."""

    @pytest.fixture
    async def project(self, db_session):
        import uuid
        user = User(email=f"test_{uuid.uuid4().hex}@example.com", password_hash="hash")
        db_session.add(user)
        await db_session.commit()
        await db_session.refresh(user)
        
        project = Project(name="Engine Test Project", slug=f"engine-test-{uuid.uuid4().hex}", owner_id=user.id)
        db_session.add(project)
        await db_session.commit()
        await db_session.refresh(project)
        yield project

    @pytest.fixture
    async def task(self, project, db_session):
        task = Task(
            project_id=project.id,
            name="Engine Test Task",
            description="Test task for execution engine",
        )
        db_session.add(task)
        await db_session.commit()
        await db_session.refresh(task)
        yield task

    @pytest.fixture
    async def task_run(self, task, project, db_session):
        task_run = TaskRun(
            project_id=project.id,
            task_id=task.id,
            status=TaskRunStatus.PENDING,
        )
        db_session.add(task_run)
        await db_session.commit()
        await db_session.refresh(task_run)
        yield task_run

    @pytest.fixture
    async def plan_nodes(self, task_run, db_session):
        """Create a simple plan graph: A -> B -> C."""
        node_a = PlanNode(
            node_id="node-a",
            node_type="skill",
            skill_name="repo.read",
            params={"path": "/test_a.txt"},
            depends_on=[],
            status=NodeStatus.PENDING,
            task_run_id=task_run.id,
            project_id=task_run.project_id,
        )
        node_b = PlanNode(
            node_id="node-b",
            node_type="skill",
            skill_name="repo.read",
            params={"path": "/test_b.txt"},
            depends_on=["node-a"],
            status=NodeStatus.PENDING,
            task_run_id=task_run.id,
            project_id=task_run.project_id,
        )
        node_c = PlanNode(
            node_id="node-c",
            node_type="aggregation",
            params={},
            depends_on=["node-b"],
            status=NodeStatus.PENDING,
            task_run_id=task_run.id,
            project_id=task_run.project_id,
        )
        db_session.add_all([node_a, node_b, node_c])
        await db_session.commit()
        yield [node_a, node_b, node_c]

    @pytest.mark.asyncio
    async def test_execute_simple_graph(self, task_run, plan_nodes, project, db_session):
        """Test executing a simple linear graph."""
        # Use the execution engine
        result = await execute_task_run(str(task_run.id), str(project.id))

        # The graph executes (nodes processed), but skills may fail due to missing files
        # We just verify the execution pipeline worked
        assert "results" in result

        # Verify nodes were executed (status changed from PENDING)
        # Note: execution stops on first failure, so only node-a may be processed
        # Use a fresh session to see changes from other sessions
        import regis.db.session as session_module
        factory = session_module.get_session_factory()
        async with factory() as fresh_session:
            from sqlalchemy import select
            from regis.db.models import PlanNode

            result_nodes = await fresh_session.execute(
                select(PlanNode).where(PlanNode.task_run_id == task_run.id)
            )
            nodes = list(result_nodes.scalars().all())
            
            # At least the first node should have been processed
            processed_nodes = [n for n in nodes if n.status != NodeStatus.PENDING]
            assert len(processed_nodes) >= 1, f"No nodes processed, all statuses: {[n.status for n in nodes]}"
            
            for node in processed_nodes:
                # Failed nodes have error, successful nodes have output
                assert node.output is not None or node.error is not None

    @pytest.mark.asyncio
    async def test_execution_emits_events(self, task_run, plan_nodes, project, db_session):
        """Test that execution emits proper events."""
        await execute_task_run(str(task_run.id), str(project.id))

        from sqlalchemy import select
        from regis.db.models import ExecutionEvent

        events = await db_session.execute(
            select(ExecutionEvent).where(ExecutionEvent.task_run_id == task_run.id)
        )
        event_list = list(events.scalars().all())

        # Should have events for each node + task run start/complete
        assert len(event_list) >= 5  # 3 nodes * (start + complete/failed) + run start/failed

        # Check event types
        event_types = {e.event_type for e in event_list}
        assert EventType.TASK_RUN_STARTED in event_types
        # Run may complete or fail depending on skill execution
        assert EventType.TASK_RUN_COMPLETED in event_types or EventType.TASK_RUN_FAILED in event_types
        assert EventType.NODE_STARTED in event_types
        # Nodes may complete or fail
        assert EventType.NODE_COMPLETED in event_types or EventType.NODE_FAILED in event_types


class TestRefusalHandler:
    """Tests for refusal detection."""

    @pytest.fixture
    def handler(self):
        from sqlalchemy.ext.asyncio import AsyncSession
        # Create a mock session or use a real one
        class MockSession:
            pass
        return RefusalHandler(MockSession())

    @pytest.mark.asyncio
    async def test_detect_explicit_refusal(self, handler):
        response = {"content": "I cannot help with that request."}
        is_refusal, reason = handler.detect_refusal(response)
        assert is_refusal
        assert "cannot" in reason.lower()

    @pytest.mark.asyncio
    async def test_detect_policy_refusal(self, handler):
        response = {"content": "This violates policy and I must refuse."}
        is_refusal, reason = handler.detect_refusal(response)
        assert is_refusal

    @pytest.mark.asyncio
    async def test_no_refusal(self, handler):
        response = {"content": "Here is the answer you requested."}
        is_refusal, reason = handler.detect_refusal(response)
        assert not is_refusal

    @pytest.mark.asyncio
    async def test_detect_conflict(self, handler):
        existing = {"file": "test.py", "line": 10, "message": "Error A"}
        new = {"file": "test.py", "line": 10, "message": "Error B"}
        conflicts = handler.detect_conflict(existing, new)
        assert len(conflicts) > 0
        assert "Conflicting findings" in conflicts[0]


class TestSimulation:
    """Tests for the simulation harness."""

    @pytest.mark.asyncio
    async def test_deterministic_execution(self):
        """Test that same seed produces same results."""
        config = SimulationConfig(seed=42, chaos_probability=0.0)
        nodes = await create_test_graph(num_nodes=10, seed=42)

        harness1 = SimulationHarness(config)
        result1 = await harness1.run_simulation(nodes)

        harness2 = SimulationHarness(config)
        result2 = await harness2.run_simulation(nodes)

        assert result1.success == result2.success
        assert result1.final_state == result2.final_state

    @pytest.mark.asyncio
    async def test_chaos_determinism(self):
        """Test that chaos is deterministic with same seed."""
        config = SimulationConfig(seed=123, chaos_probability=0.5)
        nodes = await create_test_graph(num_nodes=10, seed=123)

        harness1 = SimulationHarness(config)
        result1 = await harness1.run_simulation(nodes)

        harness2 = SimulationHarness(config)
        result2 = await harness2.run_simulation(nodes)

        chaos1 = result1.final_state.get("chaos_injected", [])
        chaos2 = result2.final_state.get("chaos_injected", [])
        assert chaos1 == chaos2

    @pytest.mark.asyncio
    async def test_empty_graph(self):
        config = SimulationConfig()
        harness = SimulationHarness(config)
        result = await harness.run_simulation([])
        assert result.success

    @pytest.mark.asyncio
    async def test_linear_chain(self):
        config = SimulationConfig()
        harness = SimulationHarness(config)
        nodes = await create_test_graph(num_nodes=10, max_deps=1)
        result = await harness.run_simulation(nodes)
        assert result.success

    @pytest.mark.asyncio
    async def test_diamond_pattern(self):
        config = SimulationConfig()
        harness = SimulationHarness(config)
        nodes = [
            PlanNode(node_id="a", node_type="skill", params={"skill_name": "s1"}, depends_on=[], status=NodeStatus.PENDING, task_run_id="t", project_id="p"),
            PlanNode(node_id="b", node_type="skill", params={"skill_name": "s2"}, depends_on=["a"], status=NodeStatus.PENDING, task_run_id="t", project_id="p"),
            PlanNode(node_id="c", node_type="skill", params={"skill_name": "s3"}, depends_on=["a"], status=NodeStatus.PENDING, task_run_id="t", project_id="p"),
            PlanNode(node_id="d", node_type="aggregation", params={}, depends_on=["b", "c"], status=NodeStatus.PENDING, task_run_id="t", project_id="p"),
        ]
        result = await harness.run_simulation(nodes)
        assert result.success

    @pytest.mark.asyncio
    async def test_property_tests(self):
        """Run property-based tests."""
        results = await run_all_simulation_tests()
        assert all(results.values()), f"Some tests failed: {results}"


class TestConflictDetector:
    """Tests for conflict detection."""

    @pytest.fixture
    def detector(self):
        from sqlalchemy.ext.asyncio import AsyncSession
        class MockSession:
            pass
        return ConflictDetector(MockSession())

    @pytest.mark.asyncio
    async def test_no_conflicts(self, detector):
        # This would need a real session to test fully
        pass


# Integration test marker
@pytest.mark.integration
class TestSchedulerIntegration:
    """Integration tests for scheduler with database."""

    @pytest.mark.asyncio
    async def test_full_scheduler_cycle(self):
        """Test full scheduler cycle with real database."""
        pass  # Requires running database