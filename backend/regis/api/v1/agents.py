"""Agent registry API endpoints (doc 08 §3.4)."""

from __future__ import annotations

from datetime import datetime, UTC
from typing import Any, Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from regis.api.deps import CurrentUser, get_db, verify_project_access
from regis.core.ids import new_id
from regis.db.models import Agent, AgentStatus, AgentVersion, AgentVersionStatus, AgentRun, AgentRunStatus

router = APIRouter(tags=["agents"])


# --- Schemas ---


class AgentBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str = Field(min_length=1, max_length=200)
    description: str | None = None


class AgentCreate(AgentBase):
    pass


class AgentRead(AgentBase):
    id: str
    project_id: str
    current_version: str | None
    status: AgentStatus
    role_template_id: str | None


class AgentUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    status: AgentStatus | None = None


class AgentVersionBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    version: str = Field(min_length=1, max_length=50)
    config: dict = Field(default_factory=dict)


class AgentVersionCreate(AgentVersionBase):
    pass


class AgentVersionRead(AgentVersionBase):
    id: str
    agent_id: str
    status: AgentVersionStatus
    validation_errors: list[dict] = Field(default_factory=list)
    approved_at: str | None = None
    approved_by: str | None = None
    retired_at: str | None = None
    retired_by: str | None = None


class AgentVersionValidateRequest(BaseModel):
    pass  # validation is automatic


class AgentVersionApproveRequest(BaseModel):
    pass  # no body needed


class AgentVersionRetireRequest(BaseModel):
    pass  # no body needed


# --- Endpoints ---


@router.get("", response_model=list[AgentRead])
async def list_agents(
    session: Annotated[AsyncSession, Depends(get_db)],
    project_id: str = Depends(verify_project_access),
    status_filter: AgentStatus | None = Query(None, alias="status"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> list[Agent]:
    """List agents in the current project."""
    stmt = select(Agent).where(Agent.project_id == project_id)
    if status_filter:
        stmt = stmt.where(Agent.status == status_filter)
    stmt = stmt.order_by(Agent.name).limit(limit).offset(offset)
    result = await session.execute(stmt)
    return list(result.scalars().all())


@router.post("", response_model=AgentRead, status_code=status.HTTP_201_CREATED)
async def create_agent(
    data: AgentCreate,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_db)],
    project_id: str = Depends(verify_project_access),
) -> Agent:
    """Create a new agent definition."""
    # Check name uniqueness within project
    existing = await session.execute(
        select(Agent).where(Agent.project_id == project_id, Agent.name == data.name)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Agent with this name already exists in project")

    agent = Agent(
        id=new_id(),
        project_id=project_id,
        name=data.name,
        description=data.description,
        status=AgentStatus.DRAFT,
    )
    session.add(agent)
    await session.commit()
    await session.refresh(agent)
    return agent


@router.get("/{agent_id}", response_model=AgentRead)
async def get_agent(
    agent_id: str,
    session: Annotated[AsyncSession, Depends(get_db)],
    project_id: str = Depends(verify_project_access),
) -> Agent:
    """Get agent definition with current version info."""
    agent = await session.get(Agent, agent_id)
    if not agent or agent.project_id != project_id:
        raise HTTPException(status_code=404, detail="Agent not found")
    return agent


@router.patch("/{agent_id}", response_model=AgentRead)
async def update_agent(
    agent_id: str,
    data: AgentUpdate,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_db)],
    project_id: str = Depends(verify_project_access),
) -> Agent:
    """Update agent definition."""
    agent = await session.get(Agent, agent_id)
    if not agent or agent.project_id != project_id:
        raise HTTPException(status_code=404, detail="Agent not found")

    if data.name is not None:
        # Check name uniqueness
        existing = await session.execute(
            select(Agent).where(
                Agent.project_id == project_id,
                Agent.name == data.name,
                Agent.id != agent_id,
            )
        )
        if existing.scalar_one_or_none():
            raise HTTPException(status_code=409, detail="Agent with this name already exists in project")
        agent.name = data.name

    if data.description is not None:
        agent.description = data.description

    if data.status is not None:
        agent.status = data.status

    await session.commit()
    await session.refresh(agent)
    return agent


@router.delete("/{agent_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_agent(
    agent_id: str,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_db)],
    project_id: str = Depends(verify_project_access),
) -> None:
    """Delete an agent (only if no approved versions exist)."""
    agent = await session.get(Agent, agent_id)
    if not agent or agent.project_id != project_id:
        raise HTTPException(status_code=404, detail="Agent not found")

    # Check for approved versions
    approved = await session.execute(
        select(AgentVersion).where(
            AgentVersion.agent_id == agent_id,
            AgentVersion.status == AgentVersionStatus.APPROVED,
        )
    )
    if approved.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Cannot delete agent with approved versions")

    await session.delete(agent)
    await session.commit()


# --- Agent Version Endpoints ---


@router.get("/{agent_id}/versions", response_model=list[AgentVersionRead])
async def list_agent_versions(
    agent_id: str,
    session: Annotated[AsyncSession, Depends(get_db)],
    project_id: str = Depends(verify_project_access),
    status_filter: AgentVersionStatus | None = Query(None, alias="status"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> list[AgentVersion]:
    """List versions of an agent."""
    # Verify agent exists and belongs to project
    agent = await session.get(Agent, agent_id)
    if not agent or agent.project_id != project_id:
        raise HTTPException(status_code=404, detail="Agent not found")

    stmt = select(AgentVersion).where(AgentVersion.agent_id == agent_id)
    if status_filter:
        stmt = stmt.where(AgentVersion.status == status_filter)
    stmt = stmt.order_by(AgentVersion.created_at.desc()).limit(limit).offset(offset)
    result = await session.execute(stmt)
    return list(result.scalars().all())


@router.post(
    "/{agent_id}/versions", response_model=AgentVersionRead, status_code=status.HTTP_201_CREATED
)
async def create_agent_version(
    agent_id: str,
    data: AgentVersionCreate,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_db)],
    project_id: str = Depends(verify_project_access),
) -> AgentVersion:
    """Create a new draft version of an agent."""
    agent = await session.get(Agent, agent_id)
    if not agent or agent.project_id != project_id:
        raise HTTPException(status_code=404, detail="Agent not found")

    # Check version uniqueness
    existing = await session.execute(
        select(AgentVersion).where(AgentVersion.agent_id == agent_id, AgentVersion.version == data.version)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Version already exists for this agent")

    version = AgentVersion(
        id=new_id(),
        agent_id=agent_id,
        version=data.version,
        config=data.config,
        status=AgentVersionStatus.DRAFT,
    )
    session.add(version)
    await session.commit()
    await session.refresh(version)
    return version


@router.get("/{agent_id}/versions/{version_id}", response_model=AgentVersionRead)
async def get_agent_version(
    agent_id: str,
    version_id: str,
    session: Annotated[AsyncSession, Depends(get_db)],
    project_id: str = Depends(verify_project_access),
) -> AgentVersion:
    """Get a specific agent version."""
    agent = await session.get(Agent, agent_id)
    if not agent or agent.project_id != project_id:
        raise HTTPException(status_code=404, detail="Agent not found")

    version = await session.get(AgentVersion, version_id)
    if not version or version.agent_id != agent_id:
        raise HTTPException(status_code=404, detail="Version not found")
    return version


@router.post("/{agent_id}/versions/{version_id}/validate", response_model=AgentVersionRead)
async def validate_agent_version(
    agent_id: str,
    version_id: str,
    request: AgentVersionValidateRequest,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_db)],
    project_id: str = Depends(verify_project_access),
) -> AgentVersion:
    """Validate an agent version (schemas, tool refs, model capabilities)."""
    agent = await session.get(Agent, agent_id)
    if not agent or agent.project_id != project_id:
        raise HTTPException(status_code=404, detail="Agent not found")

    version = await session.get(AgentVersion, version_id)
    if not version or version.agent_id != agent_id:
        raise HTTPException(status_code=404, detail="Version not found")

    # Run validation
    version.status = AgentVersionStatus.VALIDATING
    await session.commit()

    errors = await _validate_agent_config(session, project_id, version.config)
    version.validation_errors = errors

    if errors:
        version.status = AgentVersionStatus.INVALID
    else:
        version.status = AgentVersionStatus.VALID

    await session.commit()
    await session.refresh(version)
    return version


@router.post("/{agent_id}/versions/{version_id}/approve", response_model=AgentVersionRead)
async def approve_agent_version(
    agent_id: str,
    version_id: str,
    request: AgentVersionApproveRequest,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_db)],
    project_id: str = Depends(verify_project_access),
) -> AgentVersion:
    """Approve an agent version (makes it immutable)."""
    agent = await session.get(Agent, agent_id)
    if not agent or agent.project_id != project_id:
        raise HTTPException(status_code=404, detail="Agent not found")

    version = await session.get(AgentVersion, version_id)
    if not version or version.agent_id != agent_id:
        raise HTTPException(status_code=404, detail="Version not found")

    if version.status != AgentVersionStatus.VALID:
        raise HTTPException(status_code=400, detail="Only VALID versions can be approved")

    # Approve the version
    version.status = AgentVersionStatus.APPROVED
    version.approved_at = datetime.now(UTC)
    version.approved_by = current_user.id

    # Update agent's current_version
    agent.current_version = version.version
    agent.status = AgentStatus.ACTIVE

    await session.commit()
    await session.refresh(version)
    return version


@router.post("/{agent_id}/versions/{version_id}/retire", response_model=AgentVersionRead)
async def retire_agent_version(
    agent_id: str,
    version_id: str,
    request: AgentVersionRetireRequest,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_db)],
    project_id: str = Depends(verify_project_access),
) -> AgentVersion:
    """Retire an agent version."""
    agent = await session.get(Agent, agent_id)
    if not agent or agent.project_id != project_id:
        raise HTTPException(status_code=404, detail="Agent not found")

    version = await session.get(AgentVersion, version_id)
    if not version or version.agent_id != agent_id:
        raise HTTPException(status_code=404, detail="Version not found")

    if version.status == AgentVersionStatus.RETIRED:
        raise HTTPException(status_code=400, detail="Version already retired")

    version.status = AgentVersionStatus.RETIRED
    version.retired_at = datetime.now(UTC)
    version.retired_by = current_user.id

    # If this was the current version, clear it
    if agent.current_version == version.version:
        agent.current_version = None
        # Check if there are other approved versions
        other_approved = await session.execute(
            select(AgentVersion)
            .where(
                AgentVersion.agent_id == agent_id,
                AgentVersion.status == AgentVersionStatus.APPROVED,
                AgentVersion.id != version_id,
            )
            .order_by(AgentVersion.approved_at.desc())
        )
        other = other_approved.scalar_one_or_none()
        if other:
            agent.current_version = other.version
        else:
            agent.status = AgentStatus.DRAFT

    await session.commit()
    await session.refresh(version)
    return version


# --- Validation Logic ---


async def _validate_agent_config(
    session: AsyncSession, project_id: str, config: dict
) -> list[dict[str, Any]]:
    """Validate agent configuration.
    Returns list of errors (empty if valid).
    """
    errors = []

    # Required fields
    model_ref = config.get("model")
    model_info = None
    if not model_ref:
        errors.append({"field": "model", "message": "Model reference is required"})
    else:
        # Verify model exists in provider registry
        from regis.providers.registry import get_registry
        registry = get_registry()
        for provider in registry.list_providers():
            for model in provider.config.models:
                if model.id == model_ref:
                    model_info = model
                    break
            if model_info:
                break
        if not model_info:
            errors.append({"field": "model", "message": f"Model not found in provider registry: {model_ref}"})

    if not config.get("system_prompt"):
        errors.append({"field": "system_prompt", "message": "System prompt is required"})

    # Validate tools references
    tools = config.get("tools", [])
    for i, tool_ref in enumerate(tools):
        if not isinstance(tool_ref, dict):
            errors.append({"field": f"tools[{i}]", "message": "Tool reference must be an object"})
            continue
        if "skill_id" not in tool_ref and "tool_name" not in tool_ref:
            errors.append(
                {"field": f"tools[{i}]", "message": "Tool must have skill_id or tool_name"}
            )
        # Verify skill/tool exists
        if "skill_id" in tool_ref:
            from regis.runtime.skills import skill_registry
            if not skill_registry.get(tool_ref["skill_id"]):
                errors.append({"field": f"tools[{i}].skill_id", "message": f"Skill not found: {tool_ref['skill_id']}"})

    # Validate skills references
    skills = config.get("skills", [])
    for i, skill_id in enumerate(skills):
        # Verify skill exists and is approved
        from regis.runtime.skills import skill_registry
        if not skill_registry.get(skill_id):
            errors.append({"field": f"skills[{i}]", "message": f"Skill not found: {skill_id}"})
        else:
            # Check if skill is approved in database
            from regis.db.models import Skill, SkillStatus
            from sqlalchemy import select
            skill = await session.execute(
                select(Skill).where(Skill.name == skill_id, Skill.project_id == project_id)
            )
            skill_obj = skill.scalar_one_or_none()
            if skill_obj and skill_obj.status != SkillStatus.APPROVED:
                errors.append({"field": f"skills[{i}]", "message": f"Skill not approved: {skill_id}"})

    # Validate model capabilities match requirements
    if model_info:
        required_caps = config.get("required_capabilities", [])
        if config.get("tools"):
            required_caps.append("tools")
        if config.get("structured_output"):
            required_caps.append("structured_output")
        for cap in required_caps:
            if cap not in [c.value for c in model_info.capabilities]:
                errors.append({"field": "model", "message": f"Model {model_ref} does not support required capability: {cap}"})

    return errors


# --- Agent Run Schemas ---


class AgentRunBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    agent_id: str
    version_id: str
    project_id: str
    status: AgentRunStatus
    input_data: dict[str, Any] = Field(default_factory=dict)
    output_data: dict[str, Any] | None = None
    error: str | None = None
    runtime_adapter: str | None = None
    attempt_id: str | None = None
    budget_usd: float | None = None
    tokens_used: int | None = None
    cost_usd: float | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    triggered_by: str | None = None
    trigger_type: str | None = None


class AgentRunCreate(BaseModel):
    version_id: str | None = None  # If not provided, use agent's current_version
    input_data: dict[str, Any] = Field(default_factory=dict)
    runtime_adapter: str | None = Field(default=None, description="Runtime adapter to use (hermes, local)")
    budget_usd: float | None = Field(default=None, ge=0, description="Budget limit in USD")
    trigger_type: str = Field(default="api", description="Trigger type: api, schedule, webhook, chat")


class AgentRunRead(AgentRunBase):
    pass


class AgentRunListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    agent_id: str
    version_id: str
    status: AgentRunStatus
    started_at: datetime | None = None
    completed_at: datetime | None = None
    cost_usd: float | None = None
    trigger_type: str | None = None


# --- Agent Run Endpoints ---


@router.post(
    "/{agent_id}/runs", response_model=AgentRunRead, status_code=status.HTTP_201_CREATED
)
async def create_agent_run(
    agent_id: str,
    data: AgentRunCreate,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_db)],
    project_id: str = Depends(verify_project_access),
) -> AgentRun:
    """Create and start a new agent run."""
    agent = await session.get(Agent, agent_id)
    if not agent or agent.project_id != project_id:
        raise HTTPException(status_code=404, detail="Agent not found")

    # Determine version to run
    version_id = data.version_id
    if not version_id:
        if not agent.current_version:
            raise HTTPException(status_code=400, detail="Agent has no current version; specify version_id")
        # Get the version id from current_version
        version = await session.execute(
            select(AgentVersion).where(
                AgentVersion.agent_id == agent_id,
                AgentVersion.version == agent.current_version,
            )
        )
        version_obj = version.scalar_one_or_none()
        if not version_obj:
            raise HTTPException(status_code=404, detail="Current version not found")
        version_id = version_obj.id
    else:
        version = await session.get(AgentVersion, version_id)
        if not version or version.agent_id != agent_id:
            raise HTTPException(status_code=404, detail="Version not found")

    if version.status != AgentVersionStatus.APPROVED:
        raise HTTPException(status_code=400, detail="Only APPROVED versions can be run")

    # Create agent run record
    run = AgentRun(
        id=new_id(),
        agent_id=agent_id,
        version_id=version_id,
        project_id=project_id,
        status=AgentRunStatus.PENDING,
        input_data=data.input_data,
        runtime_adapter=data.runtime_adapter or "hermes",
        budget_usd=data.budget_usd,
        triggered_by=current_user.id,
        trigger_type=data.trigger_type,
        started_at=datetime.now(UTC),
    )
    session.add(run)
    await session.commit()
    await session.refresh(run)

    # Execute the agent run via runtime (background)
    from regis.runtime import get_agent_executor
    executor = get_agent_executor()
    # Run in background - don't await
    asyncio.create_task(executor.execute_run(run.id, session, background=True))

    return run


@router.get("/{agent_id}/runs", response_model=list[AgentRunListItem])
async def list_agent_runs(
    agent_id: str,
    session: Annotated[AsyncSession, Depends(get_db)],
    project_id: str = Depends(verify_project_access),
    status_filter: AgentRunStatus | None = Query(None, alias="status"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> list[AgentRun]:
    """List runs for an agent."""
    agent = await session.get(Agent, agent_id)
    if not agent or agent.project_id != project_id:
        raise HTTPException(status_code=404, detail="Agent not found")

    stmt = select(AgentRun).where(AgentRun.agent_id == agent_id)
    if status_filter:
        stmt = stmt.where(AgentRun.status == status_filter)
    stmt = stmt.order_by(AgentRun.created_at.desc()).limit(limit).offset(offset)
    result = await session.execute(stmt)
    return list(result.scalars().all())


@router.get("/{agent_id}/runs/{run_id}", response_model=AgentRunRead)
async def get_agent_run(
    agent_id: str,
    run_id: str,
    session: Annotated[AsyncSession, Depends(get_db)],
    project_id: str = Depends(verify_project_access),
) -> AgentRun:
    """Get a specific agent run."""
    agent = await session.get(Agent, agent_id)
    if not agent or agent.project_id != project_id:
        raise HTTPException(status_code=404, detail="Agent not found")

    run = await session.get(AgentRun, run_id)
    if not run or run.agent_id != agent_id:
        raise HTTPException(status_code=404, detail="Run not found")
    return run


@router.post("/{agent_id}/runs/{run_id}/cancel", response_model=AgentRunRead)
async def cancel_agent_run(
    agent_id: str,
    run_id: str,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_db)],
    project_id: str = Depends(verify_project_access),
) -> AgentRun:
    """Cancel a running agent run."""
    agent = await session.get(Agent, agent_id)
    if not agent or agent.project_id != project_id:
        raise HTTPException(status_code=404, detail="Agent not found")

    run = await session.get(AgentRun, run_id)
    if not run or run.agent_id != agent_id:
        raise HTTPException(status_code=404, detail="Run not found")

    if run.status not in (AgentRunStatus.PENDING, AgentRunStatus.RUNNING, AgentRunStatus.WAITING_APPROVAL):
        raise HTTPException(status_code=400, detail=f"Cannot cancel run in status: {run.status}")

    run.status = AgentRunStatus.CANCELLED
    run.completed_at = datetime.now(UTC)
    run.error = "Cancelled by user"

    await session.commit()
    await session.refresh(run)

    return run