"""Tests for Tasks API (P4 Orchestration)."""

from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from regis.db.models import Project, Task, TaskStatus, User


class TestTaskCRUD:
    """Tests for task CRUD operations."""

    async def test_create_task_success(
        self, client: AsyncClient, test_project: Project, member_token: str
    ):
        """Test creating a task."""
        payload = {
            "name": "test.task",
            "description": "Test task description",
            "plan": {
                "nodes": [
                    {
                        "id": "node1",
                        "type": "skill",
                        "skill_name": "test.skill",
                        "skill_version": "1.0.0",
                        "params": {"input": "test"},
                        "depends_on": [],
                    }
                ]
            },
            "default_params": {"default": "value"},
            "approval_policy": "auto",
            "tags": ["test", "example"],
        }
        response = await client.post(
            f"/api/v1/projects/{test_project.id}/tasks",
            json=payload,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "test.task"
        assert data["description"] == "Test task description"
        assert data["status"] == "draft"
        assert data["version"] == 1
        assert data["tags"] == ["test", "example"]
        assert "id" in data

    async def test_create_task_minimal(
        self, client: AsyncClient, test_project: Project, member_token: str
    ):
        """Test creating a task with minimal required fields."""
        payload = {
            "name": "minimal.task",
            "plan": {"nodes": []},
        }
        response = await client.post(
            f"/api/v1/projects/{test_project.id}/tasks",
            json=payload,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "minimal.task"
        assert data["description"] is None
        assert data["default_params"] == {}
        assert data["tags"] == []

    async def test_create_task_duplicate_fails(
        self, client: AsyncClient, test_project: Project, member_token: str
    ):
        """Test duplicate task name fails."""
        payload = {
            "name": "duplicate.task",
            "plan": {"nodes": []},
        }
        # Create first
        response = await client.post(
            f"/api/v1/projects/{test_project.id}/tasks",
            json=payload,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 201

        # Try to create duplicate
        response = await client.post(
            f"/api/v1/projects/{test_project.id}/tasks",
            json=payload,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 409

    async def test_create_task_requires_auth(
        self, client: AsyncClient, test_project: Project
    ):
        """Test creating task requires authentication."""
        payload = {"name": "test.task", "plan": {"nodes": []}}
        response = await client.post(
            f"/api/v1/projects/{test_project.id}/tasks", json=payload
        )
        assert response.status_code == 401

    async def test_create_task_forbidden(
        self, client: AsyncClient, test_project: Project, admin_token: str
    ):
        """Test creating task in project without membership fails."""
        payload = {"name": "test.task", "plan": {"nodes": []}}
        response = await client.post(
            f"/api/v1/projects/{test_project.id}/tasks",
            json=payload,
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert response.status_code == 403

    async def test_list_tasks(
        self, client: AsyncClient, test_project: Project, member_token: str, db_session: AsyncSession
    ):
        """Test listing tasks."""
        # Create a few tasks
        for i in range(3):
            task = Task(
                project_id=test_project.id,
                name=f"task.{i}",
                plan={"nodes": []},
                status=TaskStatus.DRAFT if i < 2 else TaskStatus.READY,
            )
            db_session.add(task)
        await db_session.commit()

        response = await client.get(
            f"/api/v1/projects/{test_project.id}/tasks",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 3
        assert len(data["items"]) == 3
        assert data["page"] == 1
        assert data["page_size"] == 20

    async def test_list_tasks_filter_by_status(
        self, client: AsyncClient, test_project: Project, member_token: str, db_session: AsyncSession
    ):
        """Test listing tasks with status filter."""
        for i, status in enumerate([TaskStatus.DRAFT, TaskStatus.DRAFT, TaskStatus.READY]):
            task = Task(project_id=test_project.id, name=f"task-{status.value}-{i}", plan={"nodes": []}, status=status)
            db_session.add(task)
        await db_session.commit()

        response = await client.get(
            f"/api/v1/projects/{test_project.id}/tasks?status=draft",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 2
        for item in data["items"]:
            assert item["status"] == "draft"

    async def test_list_tasks_pagination(
        self, client: AsyncClient, test_project: Project, member_token: str, db_session: AsyncSession
    ):
        """Test listing tasks with pagination."""
        for i in range(5):
            task = Task(project_id=test_project.id, name=f"page.task.{i}", plan={"nodes": []}, status=TaskStatus.DRAFT)
            db_session.add(task)
        await db_session.commit()

        response = await client.get(
            f"/api/v1/projects/{test_project.id}/tasks?page=1&page_size=2",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 5
        assert len(data["items"]) == 2
        assert data["page"] == 1
        assert data["page_size"] == 2

        response = await client.get(
            f"/api/v1/projects/{test_project.id}/tasks?page=2&page_size=2",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) == 2
        assert data["page"] == 2

    async def test_get_task_success(
        self, client: AsyncClient, test_project: Project, member_token: str, db_session: AsyncSession
    ):
        """Test getting a task by ID."""
        task = Task(project_id=test_project.id, name="get.task", plan={"nodes": []}, status=TaskStatus.DRAFT)
        db_session.add(task)
        await db_session.commit()
        await db_session.refresh(task)

        response = await client.get(
            f"/api/v1/projects/{test_project.id}/tasks/{task.id}",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == task.id
        assert data["name"] == "get.task"

    async def test_get_task_not_found(
        self, client: AsyncClient, test_project: Project, member_token: str
    ):
        """Test getting non-existent task returns 404."""
        response = await client.get(
            f"/api/v1/projects/{test_project.id}/tasks/00000000-0000-0000-0000-000000000000",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 404

    async def test_update_task_draft_only(
        self, client: AsyncClient, test_project: Project, member_token: str, db_session: AsyncSession
    ):
        """Test updating a READY task fails (only DRAFT can be modified)."""
        task = Task(
            project_id=test_project.id,
            name="update.task",
            plan={"nodes": []},
            status=TaskStatus.READY,
        )
        db_session.add(task)
        await db_session.commit()
        await db_session.refresh(task)

        response = await client.patch(
            f"/api/v1/projects/{test_project.id}/tasks/{task.id}",
            json={"description": "Updated"},
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 400

    async def test_update_task_success(
        self, client: AsyncClient, test_project: Project, member_token: str, db_session: AsyncSession
    ):
        """Test updating a DRAFT task succeeds."""
        task = Task(
            project_id=test_project.id,
            name="update.task",
            plan={"nodes": []},
            status=TaskStatus.DRAFT,
        )
        db_session.add(task)
        await db_session.commit()
        await db_session.refresh(task)

        response = await client.patch(
            f"/api/v1/projects/{test_project.id}/tasks/{task.id}",
            json={"description": "Updated description", "tags": ["updated"]},
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["description"] == "Updated description"
        assert data["tags"] == ["updated"]

    async def test_update_task_plan_increments_version(
        self, client: AsyncClient, test_project: Project, member_token: str, db_session: AsyncSession
    ):
        """Test updating task plan increments version."""
        task = Task(
            project_id=test_project.id,
            name="version.task",
            plan={"nodes": [{"id": "n1"}]},
            status=TaskStatus.DRAFT,
        )
        db_session.add(task)
        await db_session.commit()
        await db_session.refresh(task)
        assert task.version == 1

        response = await client.patch(
            f"/api/v1/projects/{test_project.id}/tasks/{task.id}",
            json={"plan": {"nodes": [{"id": "n1"}, {"id": "n2"}]}},
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["version"] == 2

    async def test_delete_task_draft_only(
        self, client: AsyncClient, test_project: Project, member_token: str, db_session: AsyncSession
    ):
        """Test deleting a READY task fails."""
        task = Task(
            project_id=test_project.id,
            name="delete.task",
            plan={"nodes": []},
            status=TaskStatus.READY,
        )
        db_session.add(task)
        await db_session.commit()
        await db_session.refresh(task)

        response = await client.delete(
            f"/api/v1/projects/{test_project.id}/tasks/{task.id}",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 400

    async def test_delete_task_success(
        self, client: AsyncClient, test_project: Project, member_token: str, db_session: AsyncSession
    ):
        """Test deleting a DRAFT task succeeds."""
        task = Task(
            project_id=test_project.id,
            name="delete.task",
            plan={"nodes": []},
            status=TaskStatus.DRAFT,
        )
        db_session.add(task)
        await db_session.commit()
        await db_session.refresh(task)

        response = await client.delete(
            f"/api/v1/projects/{test_project.id}/tasks/{task.id}",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 204

        # Verify deleted
        response = await client.get(
            f"/api/v1/projects/{test_project.id}/tasks/{task.id}",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 404


class TestTaskRunCRUD:
    """Tests for task run operations."""

    async def test_create_task_run_success(
        self, client: AsyncClient, test_project: Project, member_token: str, db_session: AsyncSession
    ):
        """Test creating a task run from a READY task."""
        task = Task(
            project_id=test_project.id,
            name="run.task",
            plan={"nodes": [{"id": "n1", "skill_name": "test.skill"}]},
            default_params={"default": "param"},
            status=TaskStatus.READY,
        )
        db_session.add(task)
        await db_session.commit()
        await db_session.refresh(task)

        payload = {"input_params": {"runtime": "value"}, "context": {"ctx": "data"}}
        response = await client.post(
            f"/api/v1/projects/{test_project.id}/tasks/{task.id}/runs",
            json=payload,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["task_id"] == task.id
        assert data["status"] == "pending"
        assert data["input_params"]["default"] == "param"
        assert data["input_params"]["runtime"] == "value"
        assert data["context"]["ctx"] == "data"
        assert "id" in data
        assert "plan_snapshot" in data

    async def test_create_task_run_requires_ready(
        self, client: AsyncClient, test_project: Project, member_token: str, db_session: AsyncSession
    ):
        """Test creating run from DRAFT task fails."""
        task = Task(
            project_id=test_project.id,
            name="draft.task",
            plan={"nodes": []},
            status=TaskStatus.DRAFT,
        )
        db_session.add(task)
        await db_session.commit()
        await db_session.refresh(task)

        response = await client.post(
            f"/api/v1/projects/{test_project.id}/tasks/{task.id}/runs",
            json={},
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 400

    async def test_create_task_run_idempotency(
        self, client: AsyncClient, test_project: Project, member_token: str, db_session: AsyncSession
    ):
        """Test idempotency key prevents duplicate runs."""
        task = Task(
            project_id=test_project.id,
            name="idem.task",
            plan={"nodes": []},
            status=TaskStatus.READY,
        )
        db_session.add(task)
        await db_session.commit()
        await db_session.refresh(task)

        payload = {"idempotency_key": "same-key"}
        response1 = await client.post(
            f"/api/v1/projects/{test_project.id}/tasks/{task.id}/runs",
            json=payload,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response1.status_code == 201
        run1_id = response1.json()["id"]

        response2 = await client.post(
            f"/api/v1/projects/{test_project.id}/tasks/{task.id}/runs",
            json=payload,
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response2.status_code == 409

    async def test_list_task_runs(
        self, client: AsyncClient, test_project: Project, member_token: str, db_session: AsyncSession
    ):
        """Test listing task runs."""
        from regis.db.models import TaskRun, TaskRunStatus

        task = Task(
            project_id=test_project.id,
            name="list.task",
            plan={"nodes": []},
            status=TaskStatus.READY,
        )
        db_session.add(task)
        await db_session.commit()
        await db_session.refresh(task)

        for i, status in enumerate([TaskRunStatus.PENDING, TaskRunStatus.RUNNING, TaskRunStatus.COMPLETED]):
            run = TaskRun(
                project_id=test_project.id,
                task_id=task.id,
                plan_snapshot={"nodes": []},
                input_params={},
                status=status,
            )
            db_session.add(run)
        await db_session.commit()

        response = await client.get(
            f"/api/v1/projects/{test_project.id}/tasks/runs",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 3
        assert len(data["items"]) == 3

    async def test_list_task_runs_filter_by_task(
        self, client: AsyncClient, test_project: Project, member_token: str, db_session: AsyncSession
    ):
        """Test listing runs filtered by task_id."""
        from regis.db.models import TaskRun, TaskRunStatus

        task1 = Task(project_id=test_project.id, name="task1", plan={"nodes": []}, status=TaskStatus.READY)
        task2 = Task(project_id=test_project.id, name="task2", plan={"nodes": []}, status=TaskStatus.READY)
        db_session.add_all([task1, task2])
        await db_session.commit()

        for task in [task1, task2]:
            run = TaskRun(
                project_id=test_project.id,
                task_id=task.id,
                plan_snapshot={"nodes": []},
                input_params={},
                status=TaskRunStatus.PENDING,
            )
            db_session.add(run)
        await db_session.commit()

        response = await client.get(
            f"/api/v1/projects/{test_project.id}/tasks/runs?task_id={task1.id}",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert data["items"][0]["task_id"] == task1.id

    async def test_get_task_run(
        self, client: AsyncClient, test_project: Project, member_token: str, db_session: AsyncSession
    ):
        """Test getting a task run by ID."""
        from regis.db.models import TaskRun, TaskRunStatus

        task = Task(project_id=test_project.id, name="get.run", plan={"nodes": []}, status=TaskStatus.READY)
        db_session.add(task)
        await db_session.commit()
        await db_session.refresh(task)

        run = TaskRun(
            project_id=test_project.id,
            task_id=task.id,
            plan_snapshot={"nodes": [{"id": "n1"}]},
            input_params={"test": "value"},
            status=TaskRunStatus.RUNNING,
        )
        db_session.add(run)
        await db_session.commit()
        await db_session.refresh(run)

        response = await client.get(
            f"/api/v1/projects/{test_project.id}/tasks/runs/{run.id}",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == run.id
        assert data["task_id"] == task.id
        assert data["input_params"]["test"] == "value"

    async def test_get_task_run_nodes(
        self, client: AsyncClient, test_project: Project, member_token: str, db_session: AsyncSession
    ):
        """Test getting nodes for a task run."""
        from regis.db.models import TaskRun, TaskRunStatus, PlanNode, NodeStatus

        task = Task(project_id=test_project.id, name="nodes.task", plan={"nodes": []}, status=TaskStatus.READY)
        db_session.add(task)
        await db_session.commit()
        await db_session.refresh(task)

        run = TaskRun(
            project_id=test_project.id,
            task_id=task.id,
            plan_snapshot={"nodes": [{"id": "n1"}, {"id": "n2"}]},
            input_params={},
            status=TaskRunStatus.RUNNING,
        )
        db_session.add(run)
        await db_session.flush()

        for node_id in ["n1", "n2"]:
            node = PlanNode(
                project_id=test_project.id,
                task_run_id=run.id,
                node_id=node_id,
                node_type="skill",
                skill_name="test.skill",
                params={},
                depends_on=[],
                status=NodeStatus.PENDING,
            )
            db_session.add(node)
        await db_session.commit()

        response = await client.get(
            f"/api/v1/projects/{test_project.id}/tasks/runs/{run.id}/nodes",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2
        assert {n["node_id"] for n in data} == {"n1", "n2"}

    async def test_get_plan_node(
        self, client: AsyncClient, test_project: Project, member_token: str, db_session: AsyncSession
    ):
        """Test getting a specific plan node."""
        from regis.db.models import TaskRun, TaskRunStatus, PlanNode, NodeStatus

        task = Task(project_id=test_project.id, name="node.task", plan={"nodes": []}, status=TaskStatus.READY)
        db_session.add(task)
        await db_session.commit()
        await db_session.refresh(task)

        run = TaskRun(
            project_id=test_project.id,
            task_id=task.id,
            plan_snapshot={"nodes": [{"id": "n1"}]},
            input_params={},
            status=TaskRunStatus.RUNNING,
        )
        db_session.add(run)
        await db_session.flush()

        node = PlanNode(
            project_id=test_project.id,
            task_run_id=run.id,
            node_id="n1",
            node_type="skill",
            skill_name="test.skill",
            params={"param": "value"},
            depends_on=[],
            status=NodeStatus.PENDING,
        )
        db_session.add(node)
        await db_session.commit()
        await db_session.refresh(node)

        response = await client.get(
            f"/api/v1/projects/{test_project.id}/tasks/runs/{run.id}/nodes/{node.id}",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["node_id"] == "n1"
        assert data["skill_name"] == "test.skill"
        assert data["params"]["param"] == "value"

    async def test_cancel_task_run(
        self, client: AsyncClient, test_project: Project, member_token: str, db_session: AsyncSession
    ):
        """Test cancelling a running task run."""
        from regis.db.models import TaskRun, TaskRunStatus, PlanNode, NodeStatus

        task = Task(project_id=test_project.id, name="cancel.task", plan={"nodes": []}, status=TaskStatus.READY)
        db_session.add(task)
        await db_session.commit()
        await db_session.refresh(task)

        run = TaskRun(
            project_id=test_project.id,
            task_id=task.id,
            plan_snapshot={"nodes": [{"id": "n1"}]},
            input_params={},
            status=TaskRunStatus.RUNNING,
        )
        db_session.add(run)
        await db_session.flush()

        node = PlanNode(
            project_id=test_project.id,
            task_run_id=run.id,
            node_id="n1",
            node_type="skill",
            status=NodeStatus.RUNNING,
        )
        db_session.add(node)
        await db_session.commit()

        response = await client.post(
            f"/api/v1/projects/{test_project.id}/tasks/runs/{run.id}/cancel",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "cancelled"
        assert data["error"] == "Cancelled by user"

    async def test_pause_resume_task_run(
        self, client: AsyncClient, test_project: Project, member_token: str, db_session: AsyncSession
    ):
        """Test pausing and resuming a task run."""
        from regis.db.models import TaskRun, TaskRunStatus

        task = Task(project_id=test_project.id, name="pause.task", plan={"nodes": []}, status=TaskStatus.READY)
        db_session.add(task)
        await db_session.commit()
        await db_session.refresh(task)

        run = TaskRun(
            project_id=test_project.id,
            task_id=task.id,
            plan_snapshot={"nodes": []},
            input_params={},
            status=TaskRunStatus.RUNNING,
        )
        db_session.add(run)
        await db_session.commit()
        await db_session.refresh(run)

        # Pause
        response = await client.post(
            f"/api/v1/projects/{test_project.id}/tasks/runs/{run.id}/pause",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        assert response.json()["status"] == "paused"

        # Resume
        response = await client.post(
            f"/api/v1/projects/{test_project.id}/tasks/runs/{run.id}/resume",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 200
        assert response.json()["status"] == "running"

    async def test_pause_non_running_fails(
        self, client: AsyncClient, test_project: Project, member_token: str, db_session: AsyncSession
    ):
        """Test pausing a non-running task run fails."""
        from regis.db.models import TaskRun, TaskRunStatus

        task = Task(project_id=test_project.id, name="pause2.task", plan={"nodes": []}, status=TaskStatus.READY)
        db_session.add(task)
        await db_session.commit()
        await db_session.refresh(task)

        run = TaskRun(
            project_id=test_project.id,
            task_id=task.id,
            plan_snapshot={"nodes": []},
            input_params={},
            status=TaskRunStatus.PENDING,
        )
        db_session.add(run)
        await db_session.commit()
        await db_session.refresh(run)

        response = await client.post(
            f"/api/v1/projects/{test_project.id}/tasks/runs/{run.id}/pause",
            headers={"Authorization": f"Bearer {member_token}"},
        )
        assert response.status_code == 400