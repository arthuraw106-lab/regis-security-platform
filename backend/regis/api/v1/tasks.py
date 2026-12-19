"""Task and TaskRun API endpoints (P4 Orchestration)."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from regis.api.deps import CurrentUser, get_db, verify_project_access
from regis.api.schemas import PaginatedResponse
from regis.db.models import (
    Attempt,
    AttemptStatus,
    ExecutionEvent,
    EventType,
    NodeStatus,
    OutboxEvent,
    PlanNode,
    Task,
    TaskRun,
    TaskRunStatus,
    TaskStatus,
)
from regis.orchestration import SchedulerPriority

router = APIRouter(tags=["tasks"])


# ============================================================================
# Schemas
# ============================================================================

class TaskBase(BaseModel):
    """Base task fields."""

    name: str = Field(..., min_length=1, max_length=100)
    description: str | None = None
    plan: dict[str, Any] = Field(default_factory=dict)
    default_params: dict[str, Any] = Field(default_factory=dict)
    approval_policy: str | None = None
    tags: list[str] = Field(default_factory=list)


class TaskCreate(TaskBase):
    """Create task request."""

    pass


class TaskUpdate(BaseModel):
    """Update task request."""

    description: str | None = None
    plan: dict[str, Any] | None = None
    default_params: dict[str, Any] | None = None
    approval_policy: str | None = None
    tags: list[str] | None = None
    status: TaskStatus | None = None


class TaskRead(TaskBase):
    """Task response."""

    id: str
    project_id: str
    version: int
    status: TaskStatus
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class TaskRunBase(BaseModel):
    """Base task run fields."""

    input_params: dict[str, Any] = Field(default_factory=dict)
    context: dict[str, Any] = Field(default_factory=dict)
    budget_usd: float | None = None
    idempotency_key: str | None = None


class TaskRunCreate(TaskRunBase):
    """Create task run request."""

    pass


class TaskRunUpdate(BaseModel):
    """Update task run request."""

    status: TaskRunStatus | None = None
    error: str | None = None


class TaskRunRead(TaskRunBase):
    """Task run response."""

    id: str
    project_id: str
    task_id: str
    plan_snapshot: dict[str, Any]
    status: TaskRunStatus
    error: str | None
    started_at: datetime | None
    completed_at: datetime | None
    budget_used_usd: float
    triggered_by: str | None
    trigger_type: str | None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class PlanNodeRead(BaseModel):
    """Plan node response."""

    id: str
    project_id: str
    task_run_id: str
    node_id: str
    node_type: str
    skill_name: str | None
    skill_version: str | None
    params: dict[str, Any]
    depends_on: list[str]
    max_retries: int
    retry_delay_ms: int
    timeout_ms: int
    status: NodeStatus
    output: dict[str, Any] | None
    error: str | None
    started_at: datetime | None
    completed_at: datetime | None
    attempt_count: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class AttemptRead(BaseModel):
    """Attempt response."""

    id: str
    project_id: str
    task_run_id: str
    node_id: str
    attempt_number: int
    status: AttemptStatus
    input_params: dict[str, Any]
    output: dict[str, Any] | None
    error: str | None
    started_at: datetime | None
    completed_at: datetime | None
    duration_ms: int | None
    executor: str | None
    mcp_token_id: str | None
    sandbox_id: str | None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ExecutionEventRead(BaseModel):
    """Execution event response."""

    id: str
    project_id: str
    task_run_id: str
    event_type: EventType
    node_id: str | None
    attempt_id: str | None
    payload: dict[str, Any]
    sequence: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ============================================================================
# Task CRUD
# ============================================================================

@router.post("", response_model=TaskRead, status_code=status.HTTP_201_CREATED)
async def create_task(
    payload: TaskCreate,
    project_id: str,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> Task:
    """Create a new task definition."""
    await verify_project_access(project_id, current_user, db)
    # Check for duplicate name
    existing = await db.execute(
        select(Task).where(Task.project_id == project_id, Task.name == payload.name)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Task with this name already exists")

    task = Task(
        project_id=project_id,
        name=payload.name,
        description=payload.description,
        plan=payload.plan,
        default_params=payload.default_params,
        approval_policy=payload.approval_policy,
        tags=payload.tags,
    )
    db.add(task)
    await db.flush()

    # Emit event
    await _emit_event(db, project_id, task.id, EventType.TASK_CREATED, {"name": task.name})

    await db.commit()
    await db.refresh(task)
    return task


@router.get("", response_model=PaginatedResponse[TaskRead])
async def list_tasks(
    project_id: str,
    current_user: CurrentUser,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: TaskStatus | None = Query(None, alias="status"),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[TaskRead]:
    """List tasks in a project."""
    await verify_project_access(project_id, current_user, db)
    stmt = select(Task).where(Task.project_id == project_id)
    if status_filter:
        stmt = stmt.where(Task.status == status_filter)
    stmt = stmt.order_by(Task.created_at.desc())

    # Count total
    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = (await db.execute(count_stmt)).scalar_one()

    # Paginate
    offset = (page - 1) * page_size
    stmt = stmt.offset(offset).limit(page_size)
    tasks = (await db.execute(stmt)).scalars().all()

    total_pages = (total + page_size - 1) // page_size
    return PaginatedResponse(
        items=[TaskRead.model_validate(t) for t in tasks],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


# ============================================================================
# Task Run CRUD
# ============================================================================

@router.post("/{task_id}/runs", response_model=TaskRunRead, status_code=status.HTTP_201_CREATED)
async def create_task_run(
    task_id: str,
    payload: TaskRunCreate,
    project_id: str,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> TaskRun:
    """Create and start a task run."""
    await verify_project_access(project_id, current_user, db)
    # Get task
    task = await db.get(Task, task_id)
    if not task or task.project_id != project_id:
        raise HTTPException(status_code=404, detail="Task not found")

    if task.status != TaskStatus.READY:
        raise HTTPException(status_code=400, detail="Task must be READY to run")

    # Check idempotency
    if payload.idempotency_key:
        existing = await db.execute(
            select(TaskRun).where(
                TaskRun.project_id == project_id,
                TaskRun.idempotency_key == payload.idempotency_key,
            )
        )
        if existing.scalar_one_or_none():
            raise HTTPException(status_code=409, detail="Run with this idempotency key already exists")

    # Merge params with task defaults
    merged_params = {**task.default_params, **payload.input_params}

    # Create plan snapshot from task plan
    plan_snapshot = task.plan.copy()

    # Determine initial status
    initial_status = TaskRunStatus.PENDING
    if task.approval_policy == "manual":
        initial_status = TaskRunStatus.NEEDS_APPROVAL

    run = TaskRun(
        project_id=project_id,
        task_id=task_id,
        input_params=merged_params,
        context=payload.context,
        plan_snapshot=plan_snapshot,
        status=initial_status,
        budget_usd=payload.budget_usd or task.plan.get("budget_usd"),
        idempotency_key=payload.idempotency_key,
        triggered_by=str(current_user.id),
        trigger_type="api",
    )
    db.add(run)
    await db.flush()

    # Create plan nodes from snapshot
    await _create_plan_nodes(db, run, plan_snapshot)

    await _emit_event(db, project_id, run.id, EventType.TASK_RUN_CREATED, {"task_id": task_id})
    await db.commit()
    await db.refresh(run)

    # Enqueue in scheduler if not waiting for approval
    if initial_status == TaskRunStatus.PENDING:
        from regis.orchestration import get_scheduler
        scheduler = get_scheduler()
        scheduler.enqueue(
            task_run_id=run.id,
            project_id=project_id,
            task_id=task_id,
            priority=SchedulerPriority.NORMAL,
            idempotency_key=payload.idempotency_key,
        )

    return run


@router.get("/runs", response_model=PaginatedResponse[TaskRunRead])
async def list_task_runs(
    project_id: str,
    current_user: CurrentUser,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    task_id: str | None = Query(None),
    status_filter: TaskRunStatus | None = Query(None, alias="status"),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[TaskRunRead]:
    """List task runs in a project."""
    await verify_project_access(project_id, current_user, db)
    stmt = select(TaskRun).where(TaskRun.project_id == project_id)
    if task_id:
        stmt = stmt.where(TaskRun.task_id == task_id)
    if status_filter:
        stmt = stmt.where(TaskRun.status == status_filter)
    stmt = stmt.order_by(TaskRun.created_at.desc())

    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = (await db.execute(count_stmt)).scalar_one()

    offset = (page - 1) * page_size
    stmt = stmt.offset(offset).limit(page_size)
    runs = (await db.execute(stmt)).scalars().all()

    total_pages = (total + page_size - 1) // page_size
    return PaginatedResponse(
        items=[TaskRunRead.model_validate(r) for r in runs],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/runs/{run_id}", response_model=TaskRunRead)
async def get_task_run(
    run_id: str,
    project_id: str,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> TaskRun:
    """Get a task run by ID."""
    await verify_project_access(project_id, current_user, db)
    run = await db.get(TaskRun, run_id)
    if not run or run.project_id != project_id:
        raise HTTPException(status_code=404, detail="Task run not found")
    return run


@router.get("/runs/{run_id}/nodes", response_model=list[PlanNodeRead])
async def get_task_run_nodes(
    run_id: str,
    project_id: str,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> list[PlanNode]:
    """Get all nodes for a task run."""
    await verify_project_access(project_id, current_user, db)
    run = await db.get(TaskRun, run_id)
    if not run or run.project_id != project_id:
        raise HTTPException(status_code=404, detail="Task run not found")

    stmt = select(PlanNode).where(PlanNode.task_run_id == run_id).order_by(PlanNode.created_at)
    nodes = (await db.execute(stmt)).scalars().all()
    return nodes


@router.get("/runs/{run_id}/nodes/{node_id}", response_model=PlanNodeRead)
async def get_plan_node(
    run_id: str,
    node_id: str,
    project_id: str,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> PlanNode:
    """Get a specific plan node."""
    await verify_project_access(project_id, current_user, db)
    node = await db.get(PlanNode, node_id)
    if not node or node.project_id != project_id or node.task_run_id != run_id:
        raise HTTPException(status_code=404, detail="Plan node not found")
    return node


@router.get("/runs/{run_id}/nodes/{node_id}/attempts", response_model=list[AttemptRead])
async def get_node_attempts(
    run_id: str,
    node_id: str,
    project_id: str,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> list[Attempt]:
    """Get all attempts for a node."""
    await verify_project_access(project_id, current_user, db)
    node = await db.get(PlanNode, node_id)
    if not node or node.project_id != project_id or node.task_run_id != run_id:
        raise HTTPException(status_code=404, detail="Plan node not found")

    stmt = select(Attempt).where(Attempt.node_id == node_id).order_by(Attempt.attempt_number)
    attempts = (await db.execute(stmt)).scalars().all()
    return attempts


@router.get("/runs/{run_id}/events", response_model=list[ExecutionEventRead])
async def get_task_run_events(
    run_id: str,
    project_id: str,
    current_user: CurrentUser,
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
) -> list[ExecutionEvent]:
    """Get execution events for a task run."""
    await verify_project_access(project_id, current_user, db)
    run = await db.get(TaskRun, run_id)
    if not run or run.project_id != project_id:
        raise HTTPException(status_code=404, detail="Task run not found")

    stmt = (
        select(ExecutionEvent)
        .where(ExecutionEvent.task_run_id == run_id)
        .order_by(ExecutionEvent.sequence)
        .offset(offset)
        .limit(limit)
    )
    events = (await db.execute(stmt)).scalars().all()
    return events


@router.post("/runs/{run_id}/cancel", response_model=TaskRunRead)
async def cancel_task_run(
    run_id: str,
    project_id: str,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> TaskRun:
    """Cancel a running task run."""
    await verify_project_access(project_id, current_user, db)
    run = await db.get(TaskRun, run_id)
    if not run or run.project_id != project_id:
        raise HTTPException(status_code=404, detail="Task run not found")

    if run.status in (TaskRunStatus.COMPLETED, TaskRunStatus.FAILED, TaskRunStatus.CANCELLED):
        raise HTTPException(status_code=400, detail="Run already finished")

    run.status = TaskRunStatus.CANCELLED
    run.completed_at = datetime.utcnow()
    run.error = "Cancelled by user"

    # Cancel pending nodes
    stmt = select(PlanNode).where(
        PlanNode.task_run_id == run_id,
        PlanNode.status.in_([NodeStatus.PENDING, NodeStatus.WAITING, NodeStatus.SCHEDULED, NodeStatus.RUNNING])
    )
    nodes = (await db.execute(stmt)).scalars().all()
    for node in nodes:
        node.status = NodeStatus.CANCELLED
        node.completed_at = datetime.utcnow()

    await _emit_event(db, project_id, run_id, EventType.TASK_RUN_CANCELLED, {"cancelled_by": current_user.id})
    await db.commit()
    await db.refresh(run)

    # Remove from scheduler
    from regis.orchestration import get_scheduler
    scheduler = get_scheduler()
    scheduler.remove(run_id)

    return run


@router.post("/runs/{run_id}/pause", response_model=TaskRunRead)
async def pause_task_run(
    run_id: str,
    project_id: str,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> TaskRun:
    """Pause a running task run."""
    await verify_project_access(project_id, current_user, db)
    run = await db.get(TaskRun, run_id)
    if not run or run.project_id != project_id:
        raise HTTPException(status_code=404, detail="Task run not found")

    if run.status != TaskRunStatus.RUNNING:
        raise HTTPException(status_code=400, detail="Only RUNNING runs can be paused")

    run.status = TaskRunStatus.PAUSED
    await _emit_event(db, project_id, run_id, EventType.TASK_RUN_PAUSED, {"paused_by": current_user.id})
    await db.commit()
    await db.refresh(run)

    # Remove from scheduler
    from regis.orchestration import get_scheduler
    scheduler = get_scheduler()
    scheduler.remove(run_id)

    return run


@router.post("/runs/{run_id}/resume", response_model=TaskRunRead)
async def resume_task_run(
    run_id: str,
    project_id: str,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> TaskRun:
    """Resume a paused task run."""
    await verify_project_access(project_id, current_user, db)
    run = await db.get(TaskRun, run_id)
    if not run or run.project_id != project_id:
        raise HTTPException(status_code=404, detail="Task run not found")

    if run.status != TaskRunStatus.PAUSED:
        raise HTTPException(status_code=400, detail="Only PAUSED runs can be resumed")

    run.status = TaskRunStatus.RUNNING
    await _emit_event(db, project_id, run_id, EventType.TASK_RUN_RESUMED, {"resumed_by": current_user.id})
    await db.commit()
    await db.refresh(run)

    # Enqueue in scheduler for resumption
    from regis.orchestration import get_scheduler
    scheduler = get_scheduler()
    scheduler.enqueue(
        task_run_id=run.id,
        project_id=project_id,
        task_id=run.task_id,
        priority=SchedulerPriority.NORMAL,
    )

    return run


# ============================================================================
# Task Run Approval
# ============================================================================

class TaskRunApprovalRequest(BaseModel):
    """Task run approval/denial request."""
    reason: str | None = None


@router.post("/runs/{run_id}/approve", response_model=TaskRunRead)
async def approve_task_run(
    run_id: str,
    project_id: str,
    current_user: CurrentUser,
    payload: TaskRunApprovalRequest | None = None,
    db: AsyncSession = Depends(get_db),
) -> TaskRun:
    """Approve a task run waiting for approval (requires project admin/owner)."""
    await verify_project_access(project_id, current_user, db)
    
    # Check admin/owner permissions
    from regis.db.models import Project, ProjectMember
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    result = await db.execute(
        select(ProjectMember).where(
            ProjectMember.project_id == project_id,
            ProjectMember.user_id == str(current_user.id),
            ProjectMember.role.in_(["owner", "admin"]),
        )
    )
    member = result.scalar_one_or_none()
    if not member and str(current_user.id) != project.owner_id:
        raise HTTPException(status_code=403, detail="Insufficient permissions to approve task runs")

    run = await db.get(TaskRun, run_id)
    if not run or run.project_id != project_id:
        raise HTTPException(status_code=404, detail="Task run not found")

    if run.status != TaskRunStatus.NEEDS_APPROVAL:
        raise HTTPException(status_code=400, detail="Task run is not waiting for approval")

    run.status = TaskRunStatus.QUEUED
    await _emit_event(db, project_id, run_id, EventType.APPROVAL_GRANTED, {"approved_by": current_user.id, "reason": payload.reason if payload else None})
    await db.commit()
    await db.refresh(run)

    # Enqueue in scheduler
    from regis.orchestration import get_scheduler
    scheduler = get_scheduler()
    scheduler.enqueue(
        task_run_id=run.id,
        project_id=project_id,
        task_id=run.task_id,
        priority=SchedulerPriority.NORMAL,
    )

    return run


@router.post("/runs/{run_id}/reject", response_model=TaskRunRead)
async def reject_task_run(
    run_id: str,
    project_id: str,
    current_user: CurrentUser,
    payload: TaskRunApprovalRequest,
    db: AsyncSession = Depends(get_db),
) -> TaskRun:
    """Reject a task run waiting for approval (requires project admin/owner)."""
    await verify_project_access(project_id, current_user, db)
    
    # Check admin/owner permissions
    from regis.db.models import Project, ProjectMember
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    result = await db.execute(
        select(ProjectMember).where(
            ProjectMember.project_id == project_id,
            ProjectMember.user_id == str(current_user.id),
            ProjectMember.role.in_(["owner", "admin"]),
        )
    )
    member = result.scalar_one_or_none()
    if not member and str(current_user.id) != project.owner_id:
        raise HTTPException(status_code=403, detail="Insufficient permissions to reject task runs")

    run = await db.get(TaskRun, run_id)
    if not run or run.project_id != project_id:
        raise HTTPException(status_code=404, detail="Task run not found")

    if run.status != TaskRunStatus.NEEDS_APPROVAL:
        raise HTTPException(status_code=400, detail="Task run is not waiting for approval")

    run.status = TaskRunStatus.CANCELLED
    run.error = f"Rejected by {current_user.id}: {payload.reason or 'No reason provided'}"
    run.completed_at = datetime.utcnow()
    await _emit_event(db, project_id, run_id, EventType.APPROVAL_DENIED, {"rejected_by": current_user.id, "reason": payload.reason})
    await db.commit()
    await db.refresh(run)

    return run


# ============================================================================
# Task Detail Routes
# ============================================================================

@router.get("/{task_id}", response_model=TaskRead)
async def get_task(
    task_id: str,
    project_id: str,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> Task:
    """Get a task by ID."""
    await verify_project_access(project_id, current_user, db)
    task = await db.get(Task, task_id)
    if not task or task.project_id != project_id:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@router.patch("/{task_id}", response_model=TaskRead)
async def update_task(
    task_id: str,
    payload: TaskUpdate,
    project_id: str,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> Task:
    """Update a task (only DRAFT tasks can be modified)."""
    await verify_project_access(project_id, current_user, db)
    task = await db.get(Task, task_id)
    if not task or task.project_id != project_id:
        raise HTTPException(status_code=404, detail="Task not found")

    if task.status != TaskStatus.DRAFT and payload.status != TaskStatus.READY:
        raise HTTPException(status_code=400, detail="Only DRAFT tasks can be modified")

    update_data = payload.model_dump(exclude_unset=True)
    if "plan" in update_data:
        task.version += 1  # Increment version on plan change
    for field, value in update_data.items():
        setattr(task, field, value)

    await db.flush()
    await _emit_event(db, project_id, task.id, EventType.TASK_UPDATED, {"name": task.name})
    await db.commit()
    await db.refresh(task)
    return task


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_task(
    task_id: str,
    project_id: str,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete a task (only DRAFT tasks)."""
    await verify_project_access(project_id, current_user, db)
    task = await db.get(Task, task_id)
    if not task or task.project_id != project_id:
        raise HTTPException(status_code=404, detail="Task not found")

    if task.status != TaskStatus.DRAFT:
        raise HTTPException(status_code=400, detail="Only DRAFT tasks can be deleted")

    await _emit_event(db, project_id, task.id, EventType.TASK_DELETED, {"name": task.name})
    await db.delete(task)
    await db.commit()


# ============================================================================
# Helper functions
# ============================================================================

async def _create_plan_nodes(db: AsyncSession, run: TaskRun, plan: dict[str, Any]) -> list[PlanNode]:
    """Create plan nodes from plan snapshot."""
    nodes = []
    for node_def in plan.get("nodes", []):
        node = PlanNode(
            project_id=run.project_id,
            task_run_id=run.id,
            node_id=node_def["id"],
            node_type=node_def.get("node_type", "skill"),
            skill_name=node_def.get("skill_name"),
            skill_version=node_def.get("skill_version"),
            params=node_def.get("params", {}),
            depends_on=node_def.get("depends_on", []),
            max_retries=node_def.get("max_retries", 0),
            retry_delay_ms=node_def.get("retry_delay_ms", 1000),
            timeout_ms=node_def.get("timeout_ms", 300000),
        )
        db.add(node)
        nodes.append(node)
    await db.flush()
    return nodes


def _serialize_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Convert UUID and other non-JSON-serializable types to strings."""
    import json
    from uuid import UUID
    from datetime import datetime

    def convert(obj: Any) -> Any:
        if isinstance(obj, UUID):
            return str(obj)
        if isinstance(obj, datetime):
            return obj.isoformat()
        if isinstance(obj, dict):
            return {k: convert(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [convert(v) for v in obj]
        return obj

    return convert(payload)


async def _emit_event(
    db: AsyncSession,
    project_id: str,
    aggregate_id: str,
    event_type: EventType,
    payload: dict[str, Any],
) -> None:
    """Emit an execution event and outbox event."""
    # Get next sequence number for this task_run
    if hasattr(event_type, 'value'):
        event_type_val = event_type.value
    else:
        event_type_val = event_type

    # For simplicity, use a simple sequence - in production use a proper sequence per task_run
    sequence_result = await db.execute(
        select(func.coalesce(func.max(ExecutionEvent.sequence), 0) + 1).where(
            ExecutionEvent.task_run_id == aggregate_id
        )
    )
    sequence = sequence_result.scalar_one()

    # Serialize payload for JSON storage
    serialized_payload = _serialize_payload(payload)

    # Create execution event
    event = ExecutionEvent(
        project_id=project_id,
        task_run_id=aggregate_id,
        event_type=event_type,
        payload=serialized_payload,
        sequence=sequence,
    )
    db.add(event)

    # Create outbox event for reliable publishing
    outbox = OutboxEvent(
        project_id=project_id,
        aggregate_type="task_run",
        aggregate_id=aggregate_id,
        event_type=event_type_val,
        payload=serialized_payload,
    )
    db.add(outbox)