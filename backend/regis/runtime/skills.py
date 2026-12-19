"""Skills module: registry, validation, and first-party skills."""

from __future__ import annotations
import logging

import json
import subprocess
import sys
import tempfile
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, ClassVar

from regis.db.models import Skill, SkillCategory, SkillStatus
from regis.db.session import session_scope
from regis.runtime.skill_validation import skill_validator, skill_activator
from regis.runtime.types import SkillManifest
from sqlalchemy import select


logger = logging.getLogger(__name__)
# SkillManifest is now imported from regis.runtime.types


class SkillExecutor(ABC):
    """Abstract skill executor."""

    @property
    @abstractmethod
    def skill_name(self) -> str:
        """Unique skill identifier."""
        ...

    @property
    @abstractmethod
    def manifest(self) -> SkillManifest:
        """Skill manifest."""
        ...

    @abstractmethod
    async def execute(self, params: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        """Execute the skill with given parameters."""
        ...

    async def validate_params(self, params: dict[str, Any]) -> tuple[bool, str | None]:
        """Validate input parameters against manifest schema."""
        required = self.manifest.parameters.get("required", [])
        for field_name in required:
            if field_name not in params:
                return False, f"Missing required parameter: {field_name}"
        return True, None


class SkillRegistry:
    """Registry for skill executors."""

    def __init__(self) -> None:
        self._skills: dict[str, SkillExecutor] = {}

    def register(self, executor: SkillExecutor) -> None:
        """Register a skill executor."""
        self._skills[executor.skill_name] = executor

    def get(self, name: str) -> SkillExecutor | None:
        """Get executor by name."""
        return self._skills.get(name)

    def list(self) -> list[str]:
        """List registered skill names."""
        return list(self._skills.keys())

    def get_manifest(self, name: str) -> SkillManifest | None:
        """Get skill manifest by name."""
        executor = self._skills.get(name)
        return executor.manifest if executor else None


# Global registry
skill_registry = SkillRegistry()


# ============================================================================
# First-party skills
# ============================================================================

class RepoReadSkill(SkillExecutor):
    """Read file(s) from repository."""

    @property
    def skill_name(self) -> str:
        return "repo.read"

    @property
    def manifest(self) -> SkillManifest:
        return SkillManifest(
            name="repo.read",
            version="1.0.0",
            category=SkillCategory.REPO,
            description="Read file contents from the repository",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "File path to read"},
                    "offset": {"type": "integer", "description": "Line offset (1-indexed)", "default": 1},
                    "limit": {"type": "integer", "description": "Max lines to read", "default": 2000},
                },
                "required": ["path"],
            },
            returns={
                "type": "object",
                "properties": {
                    "content": {"type": "string"},
                    "total_lines": {"type": "integer"},
                    "path": {"type": "string"},
                },
            },
            allowed_tools=["file_read"],
            scope_definition={"permissions": ["repo:read"]},
        )

    async def execute(self, params: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        path = params["path"]
        offset = params.get("offset", 1)
        limit = params.get("limit", 2000)

        # Security: prevent directory traversal
        try:
            resolved = Path(path).resolve()
            # In production, would check against allowed workspace
        except Exception as e:
            return {"error": f"Invalid path: {e}"}

        try:
            content = resolved.read_text(encoding="utf-8")
            lines = content.splitlines()
            start = max(0, offset - 1)
            end = min(len(lines), start + limit)
            selected = "\n".join(lines[start:end])
            return {
                "content": selected,
                "total_lines": len(lines),
                "path": str(resolved),
            }
        except Exception as e:
            return {"error": f"Failed to read file: {e}"}


class RepoWriteSkill(SkillExecutor):
    """Write file(s) to repository."""

    @property
    def skill_name(self) -> str:
        return "repo.write"

    @property
    def manifest(self) -> SkillManifest:
        return SkillManifest(
            name="repo.write",
            version="1.0.0",
            category=SkillCategory.REPO,
            description="Write file contents to the repository",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "File path to write"},
                    "content": {"type": "string", "description": "Content to write"},
                },
                "required": ["path", "content"],
            },
            returns={
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "bytes_written": {"type": "integer"},
                },
            },
            allowed_tools=["file_write"],
            scope_definition={"permissions": ["repo:write"]},
            requires_approval=True,
        )

    async def execute(self, params: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        path = params["path"]
        content = params["content"]

        try:
            resolved = Path(path).resolve()
            resolved.parent.mkdir(parents=True, exist_ok=True)
            bytes_written = resolved.write_text(content, encoding="utf-8")
            return {"path": str(resolved), "bytes_written": bytes_written}
        except Exception as e:
            return {"error": f"Failed to write file: {e}"}


class RepoListSkill(SkillExecutor):
    """List files in repository."""

    @property
    def skill_name(self) -> str:
        return "repo.list"

    @property
    def manifest(self) -> SkillManifest:
        return SkillManifest(
            name="repo.list",
            version="1.0.0",
            category=SkillCategory.REPO,
            description="List files in a directory",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Directory path", "default": "."},
                    "pattern": {"type": "string", "description": "Glob pattern", "default": "**/*"},
                },
            },
            returns={
                "type": "object",
                "properties": {
                    "files": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "path": {"type": "string"},
                                "size": {"type": "integer"},
                                "is_dir": {"type": "boolean"},
                            },
                        },
                    },
                },
            },
            allowed_tools=["file_list"],
            scope_definition={"permissions": ["repo:read"]},
        )

    async def execute(self, params: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        path = Path(params.get("path", "."))
        pattern = params.get("pattern", "**/*")

        try:
            files = []
            for p in path.glob(pattern):
                if p.is_file():
                    files.append({"path": str(p), "size": p.stat().st_size, "is_dir": False})
                elif p.is_dir():
                    files.append({"path": str(p), "size": 0, "is_dir": True})
            return {"files": files}
        except Exception as e:
            return {"error": f"Failed to list files: {e}"}


class RepoSearchSkill(SkillExecutor):
    """Search content in repository."""

    @property
    def skill_name(self) -> str:
        return "repo.search"

    @property
    def manifest(self) -> SkillManifest:
        return SkillManifest(
            name="repo.search",
            version="1.0.0",
            category=SkillCategory.REPO,
            description="Search for text patterns in repository files",
            parameters={
                "type": "object",
                "properties": {
                    "pattern": {"type": "string", "description": "Regex pattern to search"},
                    "path": {"type": "string", "description": "Directory to search", "default": "."},
                    "file_pattern": {"type": "string", "description": "File glob pattern", "default": "**/*"},
                    "limit": {"type": "integer", "description": "Max results", "default": 50},
                },
                "required": ["pattern"],
            },
            returns={
                "type": "object",
                "properties": {
                    "matches": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "file": {"type": "string"},
                                "line": {"type": "integer"},
                                "content": {"type": "string"},
                            },
                        },
                    },
                },
            },
            allowed_tools=["grep"],
            scope_definition={"permissions": ["repo:read"]},
        )

    async def execute(self, params: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        import re
        pattern = params["pattern"]
        path = Path(params.get("path", "."))
        file_pattern = params.get("file_pattern", "**/*")
        limit = params.get("limit", 50)

        try:
            regex = re.compile(pattern)
            matches = []
            count = 0

            for file_path in path.glob(file_pattern):
                if count >= limit:
                    break
                if file_path.is_file():
                    try:
                        content = file_path.read_text(encoding="utf-8")
                        for i, line in enumerate(content.splitlines(), 1):
                            if regex.search(line):
                                matches.append({
                                    "file": str(file_path),
                                    "line": i,
                                    "content": line[:200],
                                })
                                count += 1
                                if count >= limit:
                                    break
                    except UnicodeDecodeError:
                        continue

            return {"matches": matches}
        except Exception as e:
            return {"error": f"Search failed: {e}"}


class KnowledgeLookupSkill(SkillExecutor):
    """Look up knowledge from the REGIS knowledge base using hybrid search."""

    @property
    def skill_name(self) -> str:
        return "knowledge.lookup"

    @property
    def manifest(self) -> SkillManifest:
        return SkillManifest(
            name="knowledge.lookup",
            version="1.0.0",
            category=SkillCategory.KNOWLEDGE,
            description="Search the knowledge base for concepts, terms, and definitions",
            parameters={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query"},
                    "org_id": {"type": "string", "description": "Organization ID"},
                    "lang": {"type": "string", "description": "Language (en/fa)", "default": "en"},
                    "concept_kind": {"type": "string", "description": "Filter by concept kind"},
                    "category": {"type": "string", "description": "Filter by category"},
                    "scope": {"type": "string", "description": "Filter by scope"},
                    "status": {"type": "string", "description": "Filter by status", "default": "published"},
                    "limit": {"type": "integer", "description": "Max results", "default": 10},
                    "include_citations": {"type": "boolean", "description": "Include citations", "default": True},
                },
                "required": ["query", "org_id"],
            },
            returns={
                "type": "object",
                "properties": {
                    "results": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "concept_id": {"type": "string"},
                                "slug": {"type": "string"},
                                "concept_kind": {"type": "string"},
                                "category": {"type": "string"},
                                "scope": {"type": "string"},
                                "status": {"type": "string"},
                                "matched_term": {"type": "string"},
                                "term_lang": {"type": "string"},
                                "term_kind": {"type": "string"},
                                "score": {"type": "number"},
                                "search_type": {"type": "string"},
                                "version_id": {"type": "string"},
                                "citations": {"type": "array"},
                            },
                        },
                    },
                    "total": {"type": "integer"},
                },
            },
            allowed_tools=[],
            scope_definition={"permissions": ["knowledge:read"]},
        )

    async def execute(self, params: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        # Get database session from context
        db = context.get("db")
        if not db:
            return {"error": "Database session not available in context"}

        query = params["query"]
        org_id = params["org_id"]
        lang = params.get("lang", "en")
        concept_kind = params.get("concept_kind")
        category = params.get("category")
        scope = params.get("scope")
        status = params.get("status", "published")
        limit = params.get("limit", 10)
        include_citations = params.get("include_citations", True)

        try:
            from regis.services.search_service import HybridSearchService
            from uuid import UUID

            search_service = HybridSearchService(
                db=db,
                keyword_weight=0.4,
                semantic_weight=0.6,
                fusion_method="rrf",
            )

            results, total = await search_service.search(
                query=query,
                org_id=UUID(org_id),
                lang=lang,
                concept_kind=concept_kind,
                category=category,
                scope=scope,
                status=status,
                page=1,
                page_size=limit,
                include_citations=include_citations,
            )

            return {
                "results": [
                    {
                        "concept_id": str(r.concept_id),
                        "slug": r.slug,
                        "concept_kind": r.concept_kind,
                        "category": r.category,
                        "scope": r.scope,
                        "status": r.status,
                        "matched_term": r.matched_term,
                        "term_lang": r.term_lang,
                        "term_kind": r.term_kind,
                        "score": r.score,
                        "search_type": r.search_type,
                        "version_id": str(r.version_id) if r.version_id else None,
                        "citations": r.citations,
                    }
                    for r in results
                ],
                "total": total,
            }
        except Exception as e:
            logger.error(f"Knowledge lookup failed: {e}")
            return {"error": f"Knowledge lookup failed: {e}"}


class FindingProposeSkill(SkillExecutor):
    """Propose a finding/observation."""

    @property
    def skill_name(self) -> str:
        return "finding.propose"

    @property
    def manifest(self) -> SkillManifest:
        return SkillManifest(
            name="finding.propose",
            version="1.0.0",
            category=SkillCategory.FINDING,
            description="Propose a finding or observation for review",
            parameters={
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "Finding title"},
                    "description": {"type": "string", "description": "Detailed description"},
                    "severity": {"type": "string", "enum": ["low", "medium", "high", "critical"], "default": "medium"},
                    "category": {"type": "string", "description": "Finding category"},
                    "evidence": {"type": "object", "description": "Supporting evidence"},
                },
                "required": ["title", "description"],
            },
            returns={
                "type": "object",
                "properties": {
                    "finding_id": {"type": "string"},
                    "status": {"type": "string"},
                },
            },
            allowed_tools=[],
            scope_definition={"permissions": ["finding:write"]},
            requires_approval=True,
        )

    async def execute(self, params: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        import uuid
        finding_id = str(uuid.uuid4())
        return {
            "finding_id": finding_id,
            "status": "proposed",
            "message": "Finding submitted for review",
        }


class MemoryQuerySkill(SkillExecutor):
    """Query agent memory (stub)."""

    @property
    def skill_name(self) -> str:
        return "memory.query"

    @property
    def manifest(self) -> SkillManifest:
        return SkillManifest(
            name="memory.query",
            version="1.0.0",
            category=SkillCategory.MEMORY,
            description="Query persistent memory (stub)",
            parameters={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Memory query"},
                    "namespace": {"type": "string", "description": "Memory namespace", "default": "default"},
                    "limit": {"type": "integer", "description": "Max results", "default": 10},
                },
                "required": ["query"],
            },
            returns={
                "type": "object",
                "properties": {
                    "results": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "key": {"type": "string"},
                                "value": {"type": "string"},
                                "score": {"type": "number"},
                            },
                        },
                    },
                },
            },
            allowed_tools=[],
            scope_definition={"permissions": ["memory:read"]},
        )

    async def execute(self, params: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        # Stub implementation
        query = params["query"]
        return {
            "results": [
                {"key": "example", "value": f"Memory result for: {query}", "score": 0.9}
            ]
        }


class MemoryProposeSkill(SkillExecutor):
    """Propose a memory entry (stub)."""

    @property
    def skill_name(self) -> str:
        return "memory.propose"

    @property
    def manifest(self) -> SkillManifest:
        return SkillManifest(
            name="memory.propose",
            version="1.0.0",
            category=SkillCategory.MEMORY,
            description="Propose a memory entry for storage (stub)",
            parameters={
                "type": "object",
                "properties": {
                    "key": {"type": "string", "description": "Memory key"},
                    "value": {"type": "string", "description": "Memory value"},
                    "namespace": {"type": "string", "description": "Memory namespace", "default": "default"},
                    "tags": {"type": "array", "items": {"type": "string"}, "default": []},
                },
                "required": ["key", "value"],
            },
            returns={
                "type": "object",
                "properties": {
                    "memory_id": {"type": "string"},
                    "status": {"type": "string"},
                },
            },
            allowed_tools=[],
            scope_definition={"permissions": ["memory:write"]},
            requires_approval=True,
        )

    async def execute(self, params: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        import uuid
        memory_id = str(uuid.uuid4())
        return {
            "memory_id": memory_id,
            "status": "proposed",
            "message": "Memory entry proposed for storage",
        }


class AnalyzerRunStaticSkill(SkillExecutor):
    """Run static analysis (stub)."""

    @property
    def skill_name(self) -> str:
        return "analyzer.run.static"

    @property
    def manifest(self) -> SkillManifest:
        return SkillManifest(
            name="analyzer.run.static",
            version="1.0.0",
            category=SkillCategory.ANALYZER,
            description="Run static code analysis (stub)",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Path to analyze"},
                    "tool": {"type": "string", "description": "Analysis tool", "enum": ["ruff", "mypy", "bandit", "eslint"], "default": "ruff"},
                },
                "required": ["path"],
            },
            returns={
                "type": "object",
                "properties": {
                    "issues": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "file": {"type": "string"},
                                "line": {"type": "integer"},
                                "column": {"type": "integer"},
                                "code": {"type": "string"},
                                "message": {"type": "string"},
                                "severity": {"type": "string"},
                            },
                        },
                    },
                },
            },
            allowed_tools=["static_analysis"],
            scope_definition={"permissions": ["analyzer:run"]},
        )

    async def execute(self, params: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        path = params["path"]
        tool = params.get("tool", "ruff")

        try:
            if tool == "ruff":
                result = subprocess.run(
                    [sys.executable, "-m", "ruff", "check", "--output-format=json", path],
                    capture_output=True,
                    text=True,
                    timeout=60,
                )
                if result.stdout:
                    issues = json.loads(result.stdout)
                    return {"issues": issues}
            return {"issues": [], "message": f"Tool {tool} not implemented in stub"}
        except Exception as e:
            return {"error": f"Analysis failed: {e}"}


def register_first_party_skills() -> None:
    """Register all first-party skills."""
    skill_registry.register(RepoReadSkill())
    skill_registry.register(RepoWriteSkill())
    skill_registry.register(RepoListSkill())
    skill_registry.register(RepoSearchSkill())
    skill_registry.register(KnowledgeLookupSkill())
    skill_registry.register(FindingProposeSkill())
    skill_registry.register(MemoryQuerySkill())
    skill_registry.register(MemoryProposeSkill())
    skill_registry.register(AnalyzerRunStaticSkill())


async def sync_skills_to_db(project_id: str) -> int:
    """Sync registered skills to database."""
    count = 0
    async with session_scope() as session:
        for name in skill_registry.list():
            executor = skill_registry.get(name)
            if not executor:
                continue

            manifest = executor.manifest

            # Validate manifest before syncing
            validation_result = skill_validator.validate_manifest(manifest)
            if not validation_result.valid:
                # Log warning but continue with other skills
                print(f"Warning: Skill {name} validation failed: {validation_result.errors}")
                continue

            # Check if skill exists
            from sqlalchemy import select
            result = await session.execute(
                select(Skill).where(
                    Skill.project_id == project_id,
                    Skill.name == manifest.name,
                    Skill.version == manifest.version,
                )
            )
            skill = result.scalar_one_or_none()

            if not skill:
                skill = Skill(
                    project_id=project_id,
                    name=manifest.name,
                    version=manifest.version,
                    category=manifest.category,
                    description=manifest.description,
                    manifest={
                        "parameters": manifest.parameters,
                        "returns": manifest.returns,
                        "examples": manifest.examples,
                        "requires_approval": manifest.requires_approval,
                        "allowed_tools": manifest.allowed_tools,
                        "max_duration_ms": manifest.max_duration_ms,
                        "max_tokens": manifest.max_tokens,
                        "budget_usd": manifest.budget_usd,
                        "scope_definition": manifest.scope_definition,
                    },
                    status=SkillStatus.APPROVED,
                    approval_policy="default",
                )
                session.add(skill)
                count += 1
            else:
                # Update manifest
                skill.manifest = {
                    "parameters": manifest.parameters,
                    "returns": manifest.returns,
                    "examples": manifest.examples,
                    "requires_approval": manifest.requires_approval,
                    "allowed_tools": manifest.allowed_tools,
                    "max_duration_ms": manifest.max_duration_ms,
                    "max_tokens": manifest.max_tokens,
                    "budget_usd": manifest.budget_usd,
                    "scope_definition": manifest.scope_definition,
                }
                count += 1

        await session.commit()

    return count