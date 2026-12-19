"""Template-based planner: generates execution DAGs from plan templates."""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from regis.db.models import (
    NodeStatus,
    PlanNode,
    Task,
    TaskDefinition,
    TaskRun,
    TaskRunStatus,
)
from regis.db.session import session_scope
from sqlalchemy import select


# ============================================================================
# Plan Template Definitions
# ============================================================================

class TemplateType(str, Enum):
    """Built-in plan template types."""
    CODE_REVIEW = "code_review"
    VULNERABILITY_SCAN = "vulnerability_scan"
    DOCUMENT_ANALYSIS = "document_analysis"
    RESEARCH_TASK = "research_task"
    CUSTOM = "custom"


@dataclass
class PlanTemplate:
    """Plan template definition."""
    name: str
    description: str
    template_type: TemplateType
    parameters: dict[str, Any]  # JSON schema for template parameters
    node_templates: list["NodeTemplate"]
    edges: list[tuple[str, str]]  # (from_node_id, to_node_id)


@dataclass
class NodeTemplate:
    """Template for a single plan node."""
    node_id: str
    name: str
    node_type: str  # "skill", "verification", "aggregation", "conditional", "parallel"
    task_definition_name: str | None = None  # References TaskDefinition by name
    skill_name: str | None = None
    config: dict[str, Any] = field(default_factory=dict)
    depends_on: list[str] = field(default_factory=list)
    is_verification: bool = False
    is_aggregation: bool = False


# ============================================================================
# Built-in Templates
# ============================================================================

def get_builtin_templates() -> dict[TemplateType, PlanTemplate]:
    """Get all built-in plan templates."""
    return {
        TemplateType.CODE_REVIEW: PlanTemplate(
            name="Code Review",
            description="Automated code review with static analysis and LLM review",
            template_type=TemplateType.CODE_REVIEW,
            parameters={
                "type": "object",
                "properties": {
                    "repo_path": {"type": "string", "description": "Repository path to review"},
                    "focus_areas": {"type": "array", "items": {"type": "string"}, "default": ["security", "quality", "performance"]},
                    "include_tests": {"type": "boolean", "default": True},
                },
                "required": ["repo_path"],
            },
            node_templates=[
                NodeTemplate(
                    node_id="static_analysis",
                    name="Static Analysis",
                    node_type="skill",
                    skill_name="analyzer.run_static",
                    config={"tool": "ruff"},
                    depends_on=[],
                ),
                NodeTemplate(
                    node_id="security_scan",
                    name="Security Scan",
                    node_type="skill",
                    skill_name="analyzer.run_static",
                    config={"tool": "bandit"},
                    depends_on=[],
                ),
                NodeTemplate(
                    node_id="llm_review",
                    name="LLM Code Review",
                    node_type="skill",
                    task_definition_name="code_review_llm",
                    depends_on=["static_analysis", "security_scan"],
                ),
                NodeTemplate(
                    node_id="aggregate_findings",
                    name="Aggregate Findings",
                    node_type="aggregation",
                    config={"merge_strategy": "union"},
                    depends_on=["llm_review"],
                    is_aggregation=True,
                ),
                NodeTemplate(
                    node_id="verify_findings",
                    name="Verify Findings",
                    node_type="verification",
                    config={"min_confidence": 0.7},
                    depends_on=["aggregate_findings"],
                    is_verification=True,
                ),
            ],
            edges=[
                ("static_analysis", "llm_review"),
                ("security_scan", "llm_review"),
                ("llm_review", "aggregate_findings"),
                ("aggregate_findings", "verify_findings"),
            ],
        ),
        TemplateType.VULNERABILITY_SCAN: PlanTemplate(
            name="Vulnerability Scan",
            description="Comprehensive vulnerability scanning with multiple tools",
            template_type=TemplateType.VULNERABILITY_SCAN,
            parameters={
                "type": "object",
                "properties": {
                    "target": {"type": "string", "description": "Target to scan (repo, image, url)"},
                    "scan_types": {"type": "array", "items": {"type": "string"}, "default": ["sast", "deps", "secrets"]},
                },
                "required": ["target"],
            },
            node_templates=[
                NodeTemplate(
                    node_id="sast_scan",
                    name="SAST Scan",
                    node_type="skill",
                    skill_name="analyzer.run_static",
                    config={"tool": "bandit"},
                    depends_on=[],
                ),
                NodeTemplate(
                    node_id="dep_scan",
                    name="Dependency Scan",
                    node_type="skill",
                    skill_name="analyzer.run_static",
                    config={"tool": "pip_audit"},
                    depends_on=[],
                ),
                NodeTemplate(
                    node_id="secret_scan",
                    name="Secret Scan",
                    node_type="skill",
                    skill_name="repo.search",
                    config={"pattern": "(api_key|secret|password|token)\\s*="},
                    depends_on=[],
                ),
                NodeTemplate(
                    node_id="merge_results",
                    name="Merge Scan Results",
                    node_type="aggregation",
                    config={"merge_strategy": "union"},
                    depends_on=["sast_scan", "dep_scan", "secret_scan"],
                    is_aggregation=True,
                ),
                NodeTemplate(
                    node_id="verify_vulns",
                    name="Verify Vulnerabilities",
                    node_type="verification",
                    config={"require_evidence": True},
                    depends_on=["merge_results"],
                    is_verification=True,
                ),
            ],
            edges=[
                ("sast_scan", "merge_results"),
                ("dep_scan", "merge_results"),
                ("secret_scan", "merge_results"),
                ("merge_results", "verify_vulns"),
            ],
        ),
        TemplateType.DOCUMENT_ANALYSIS: PlanTemplate(
            name="Document Analysis",
            description="Analyze documents for insights, summaries, and action items",
            template_type=TemplateType.DOCUMENT_ANALYSIS,
            parameters={
                "type": "object",
                "properties": {
                    "document_ids": {"type": "array", "items": {"type": "string"}},
                    "analysis_types": {"type": "array", "items": {"type": "string"}, "default": ["summary", "entities", "action_items"]},
                },
                "required": ["document_ids"],
            },
            node_templates=[
                NodeTemplate(
                    node_id="extract_content",
                    name="Extract Document Content",
                    node_type="skill",
                    skill_name="repo.read",
                    config={},
                    depends_on=[],
                ),
                NodeTemplate(
                    node_id="summarize",
                    name="Summarize Documents",
                    node_type="skill",
                    task_definition_name="document_summarize",
                    depends_on=["extract_content"],
                ),
                NodeTemplate(
                    node_id="extract_entities",
                    name="Extract Entities",
                    node_type="skill",
                    task_definition_name="entity_extraction",
                    depends_on=["extract_content"],
                ),
                NodeTemplate(
                    node_id="action_items",
                    name="Extract Action Items",
                    node_type="skill",
                    task_definition_name="action_item_extraction",
                    depends_on=["extract_content"],
                ),
                NodeTemplate(
                    node_id="aggregate_analysis",
                    name="Aggregate Analysis Results",
                    node_type="aggregation",
                    config={"merge_strategy": "combine"},
                    depends_on=["summarize", "extract_entities", "action_items"],
                    is_aggregation=True,
                ),
            ],
            edges=[
                ("extract_content", "summarize"),
                ("extract_content", "extract_entities"),
                ("extract_content", "action_items"),
                ("summarize", "aggregate_analysis"),
                ("extract_entities", "aggregate_analysis"),
                ("action_items", "aggregate_analysis"),
            ],
        ),
        TemplateType.RESEARCH_TASK: PlanTemplate(
            name="Research Task",
            description="Multi-source research with verification",
            template_type=TemplateType.RESEARCH_TASK,
            parameters={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Research query"},
                    "sources": {"type": "array", "items": {"type": "string"}, "default": ["web", "knowledge"]},
                    "depth": {"type": "integer", "default": 2, "minimum": 1, "maximum": 5},
                },
                "required": ["query"],
            },
            node_templates=[
                NodeTemplate(
                    node_id="web_search",
                    name="Web Search",
                    node_type="skill",
                    skill_name="knowledge.lookup",
                    config={"source": "web"},
                    depends_on=[],
                ),
                NodeTemplate(
                    node_id="knowledge_search",
                    name="Knowledge Base Search",
                    node_type="skill",
                    skill_name="knowledge.lookup",
                    config={"source": "internal"},
                    depends_on=[],
                ),
                NodeTemplate(
                    node_id="synthesize",
                    name="Synthesize Findings",
                    node_type="skill",
                    task_definition_name="research_synthesis",
                    depends_on=["web_search", "knowledge_search"],
                ),
                NodeTemplate(
                    node_id="verify_claims",
                    name="Verify Claims",
                    node_type="verification",
                    config={"require_citations": True},
                    depends_on=["synthesize"],
                    is_verification=True,
                ),
            ],
            edges=[
                ("web_search", "synthesize"),
                ("knowledge_search", "synthesize"),
                ("synthesize", "verify_claims"),
            ],
        ),
    }


# ============================================================================
# Planner Interface
# ============================================================================

class Planner(ABC):
    """Abstract planner interface."""

    @abstractmethod
    async def create_plan_from_template(
        self,
        template_type: TemplateType,
        parameters: dict[str, Any],
        project_id: str,
        task_id: str | None = None,
    ) -> TaskRun:
        """Create a plan from a template (returns TaskRun with plan nodes)."""
        ...

    @abstractmethod
    async def create_custom_plan(
        self,
        name: str,
        description: str,
        nodes: list[NodeTemplate],
        edges: list[tuple[str, str]],
        project_id: str,
        task_id: str | None = None,
    ) -> TaskRun:
        """Create a custom plan from node definitions."""
        ...

    @abstractmethod
    async def validate_plan(self, task_run: TaskRun) -> tuple[bool, list[str]]:
        """Validate a plan for correctness (no cycles, all refs exist, etc.)."""
        ...


class TemplatePlanner(Planner):
    """Template-based planner implementation."""

    def __init__(self) -> None:
        self.templates = get_builtin_templates()

    def get_template(self, template_type: TemplateType) -> PlanTemplate | None:
        """Get a template by type."""
        return self.templates.get(template_type)

    def list_templates(self) -> list[PlanTemplate]:
        """List all available templates."""
        return list(self.templates.values())

    async def create_plan_from_template(
        self,
        template_type: TemplateType,
        parameters: dict[str, Any],
        project_id: str,
        task_id: str | None = None,
    ) -> TaskRun:
        """Create a plan from a template."""
        template = self.templates.get(template_type)
        if not template:
            raise ValueError(f"Unknown template type: {template_type}")

        # Validate parameters against template schema
        self._validate_parameters(template.parameters, parameters)

        return await self.create_custom_plan(
            name=f"{template.name} - {datetime.now(timezone.utc).isoformat()}",
            description=template.description,
            nodes=template.node_templates,
            edges=template.edges,
            project_id=project_id,
            task_id=task_id,
        )

    async def create_custom_plan(
        self,
        name: str,
        description: str,
        nodes: list[NodeTemplate],
        edges: list[tuple[str, str]],
        project_id: str,
        task_id: str | None = None,
    ) -> TaskRun:
        """Create a custom plan from node definitions."""
        # Validate the DAG
        valid, errors = self._validate_dag(nodes, edges)
        if not valid:
            raise ValueError(f"Invalid plan DAG: {'; '.join(errors)}")

        async with session_scope() as session:
            # Create a TaskRun to hold the plan
            # If task_id provided, use that task; otherwise create a temp task
            if task_id:
                task_result = await session.execute(
                    select(Task).where(Task.id == task_id, Task.project_id == project_id)
                )
                task = task_result.scalar_one_or_none()
                if not task:
                    raise ValueError(f"Task not found: {task_id}")
            else:
                # Create a synthetic task for this plan
                task = Task(
                    project_id=project_id,
                    name=name,
                    description=description,
                    definition_id=None,  # No definition for ad-hoc plans
                )
                session.add(task)
                await session.flush()
                task_id = task.id

            # Create TaskRun
            task_run = TaskRun(
                project_id=project_id,
                task_id=task_id,
                status=TaskRunStatus.PENDING,
                input={"plan_name": name, "plan_description": description},
            )
            session.add(task_run)
            await session.flush()

            # Create plan nodes
            for node_template in nodes:
                node = PlanNode(
                    project_id=project_id,
                    task_run_id=task_run.id,
                    node_id=node_template.node_id,
                    name=node_template.name,
                    node_type=node_template.node_type,
                    skill_name=node_template.skill_name,
                    params=node_template.config,
                    depends_on=node_template.depends_on,
                    status=NodeStatus.PENDING,
                )
                session.add(node)

            await session.commit()
            await session.refresh(task_run)

        return task_run

    async def validate_plan(self, task_run: TaskRun) -> tuple[bool, list[str]]:
        """Validate a plan for correctness."""
        async with session_scope() as session:
            result = await session.execute(
                select(PlanNode).where(PlanNode.task_run_id == task_run.id)
            )
            nodes = list(result.scalars().all())

        node_templates = [self._node_to_template(n) for n in nodes]
        edges = []
        for node in node_templates:
            for dep in node.depends_on:
                edges.append((dep, node.node_id))

        return self._validate_dag(node_templates, edges)

    def _validate_parameters(self, schema: dict[str, Any], params: dict[str, Any]) -> None:
        """Validate parameters against JSON schema."""
        import jsonschema
        validator = jsonschema.Draft202012Validator(schema)
        errors = list(validator.iter_errors(params))
        if errors:
            raise ValueError(f"Invalid parameters: {'; '.join(e.message for e in errors)}")

    def _validate_dag(
        self,
        nodes: list[NodeTemplate],
        edges: list[tuple[str, str]],
    ) -> tuple[bool, list[str]]:
        """Validate DAG structure: no cycles, all refs exist, etc."""
        errors = []
        node_ids = {n.node_id for n in nodes}

        # Check all edge references exist
        for from_id, to_id in edges:
            if from_id not in node_ids:
                errors.append(f"Edge references unknown node: {from_id}")
            if to_id not in node_ids:
                errors.append(f"Edge references unknown node: {to_id}")

        # Check for cycles using Kahn's algorithm
        if not errors:
            adj = {nid: [] for nid in node_ids}
            indegree = {nid: 0 for nid in node_ids}
            for from_id, to_id in edges:
                adj[from_id].append(to_id)
                indegree[to_id] += 1

            queue = [nid for nid in node_ids if indegree[nid] == 0]
            visited = 0
            while queue:
                nid = queue.pop()
                visited += 1
                for neighbor in adj[nid]:
                    indegree[neighbor] -= 1
                    if indegree[neighbor] == 0:
                        queue.append(neighbor)

            if visited != len(node_ids):
                errors.append("Plan contains cycles")

        # Check for orphan nodes (no in/out edges and not single node)
        if len(nodes) > 1:
            connected = set()
            for f, t in edges:
                connected.add(f)
                connected.add(t)
            for nid in node_ids:
                if nid not in connected:
                    errors.append(f"Orphan node (no connections): {nid}")

        return len(errors) == 0, errors

    def _node_to_template(self, node: PlanNode) -> NodeTemplate:
        return NodeTemplate(
            node_id=node.node_id,
            name=node.name,
            node_type=node.node_type,
            task_definition_name=node.params.get("task_definition_name"),
            skill_name=node.skill_name,
            config=node.params,
            depends_on=node.depends_on,
            is_verification=node.node_type == "verification",
            is_aggregation=node.node_type == "aggregation",
        )


# Global planner instance
planner = TemplatePlanner()


# ============================================================================
# Plan Execution Helpers
# ============================================================================

async def get_executable_nodes(task_run_id: str) -> list[PlanNode]:
    """Get nodes that are ready to execute (all dependencies completed)."""
    async with session_scope() as session:
        result = await session.execute(
            select(PlanNode).where(PlanNode.task_run_id == task_run_id)
        )
        all_nodes = list(result.scalars().all())

    # Build dependency graph
    completed = {n.node_id for n in all_nodes if n.status == NodeStatus.COMPLETED}

    executable = []
    for node in all_nodes:
        if node.status in (NodeStatus.PENDING, NodeStatus.WAITING, NodeStatus.SCHEDULED):
            deps_met = all(dep in completed for dep in node.depends_on)
            if deps_met:
                executable.append(node)

    return executable


async def mark_node_status(
    task_run_id: str,
    node_id: str,
    status: NodeStatus,
    output: dict[str, Any] | None = None,
    error: str | None = None,
) -> PlanNode | None:
    """Update node execution status."""
    from datetime import datetime, timezone

    async with session_scope() as session:
        result = await session.execute(
            select(PlanNode).where(
                PlanNode.task_run_id == task_run_id,
                PlanNode.node_id == node_id,
            )
        )
        node = result.scalar_one_or_none()
        if not node:
            return None

        node.status = status
        if output is not None:
            node.output = output
        if error is not None:
            node.error = error
        if status == NodeStatus.RUNNING:
            node.started_at = datetime.now(timezone.utc)
        elif status in (NodeStatus.COMPLETED, NodeStatus.FAILED):
            node.completed_at = datetime.now(timezone.utc)

        await session.commit()
        await session.refresh(node)

    return node