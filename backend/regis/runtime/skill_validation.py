"""Skill validation pipeline: manifest schema validation, security checks, policy enforcement."""

from __future__ import annotations

import jsonschema
import re
from dataclasses import dataclass
from typing import Any

from regis.db.models import SkillCategory, SkillStatus
from regis.runtime.types import SkillManifest
from sqlalchemy import select, update


# JSON Schema for skill manifest validation
MANIFEST_SCHEMA = {
    "type": "object",
    "required": [
        "name", "version", "category", "description",
        "parameters", "returns", "examples",
        "requires_approval", "scope_definition", "allowed_tools",
        "max_duration_ms", "max_tokens", "budget_usd"
    ],
    "properties": {
        "name": {"type": "string", "pattern": r"^[a-z][a-z0-9.]*$"},
        "version": {"type": "string", "pattern": r"^\d+\.\d+\.\d+$"},
        "category": {"type": "string", "enum": [c.value for c in SkillCategory]},
        "description": {"type": "string", "minLength": 1, "maxLength": 500},
        "parameters": {"type": "object"},
        "returns": {"type": "object"},
        "examples": {"type": "array", "items": {"type": "object"}},
        "requires_approval": {"type": "boolean"},
        "scope_definition": {"type": "object"},
        "allowed_tools": {"type": "array", "items": {"type": "string"}},
        "max_duration_ms": {"type": "integer", "minimum": 1000, "maximum": 3600000},
        "max_tokens": {"type": "integer", "minimum": 1, "maximum": 100000},
        "budget_usd": {"type": "number", "minimum": 0, "maximum": 1000},
    },
    "additionalProperties": False,
}

# Allowed tool names (whitelist for security)
ALLOWED_TOOLS = {
    "file_read", "file_write", "file_list", "grep",
    "web_search", "web_fetch", "api_call",
    "static_analysis", "database_query", "shell_exec",
    "mcp_call", "memory_read", "memory_write",
}

# Dangerous patterns in source code
DANGEROUS_PATTERNS = [
    r"__import__\s*\(",
    r"eval\s*\(",
    r"exec\s*\(",
    r"compile\s*\(",
    r"subprocess\.(run|Popen|call)",
    r"os\.(system|popen|spawn)",
    r"pickle\.loads?",
    r"marshal\.loads?",
    r"input\s*\(",
    r"open\s*\(.*['\"]w",
    r"shutil\.rmtree",
    r"os\.remove",
    r"pathlib.*\.unlink",
]


@dataclass
class ValidationResult:
    """Result of skill validation."""
    valid: bool
    errors: list[str]
    warnings: list[str]


class SkillValidator:
    """Validates skill manifests and source code."""

    def __init__(self) -> None:
        self.schema_validator = jsonschema.Draft202012Validator(MANIFEST_SCHEMA)

    def validate_manifest(self, manifest: SkillManifest) -> ValidationResult:
        """Validate skill manifest against schema and policies."""
        errors = []
        warnings = []

        # Schema validation
        try:
            manifest_dict = {
                "name": manifest.name,
                "version": manifest.version,
                "category": manifest.category.value,
                "description": manifest.description,
                "parameters": manifest.parameters,
                "returns": manifest.returns,
                "examples": manifest.examples,
                "requires_approval": manifest.requires_approval,
                "scope_definition": manifest.scope_definition,
                "allowed_tools": manifest.allowed_tools,
                "max_duration_ms": manifest.max_duration_ms,
                "max_tokens": manifest.max_tokens,
                "budget_usd": manifest.budget_usd,
            }
            self.schema_validator.validate(manifest_dict)
        except jsonschema.ValidationError as e:
            errors.append(f"Schema validation failed: {e.message}")

        # Tool whitelist check
        for tool in manifest.allowed_tools:
            if tool not in ALLOWED_TOOLS:
                errors.append(f"Tool '{tool}' not in allowed tools list")

        # Scope definition check
        if manifest.requires_approval and not manifest.scope_definition:
            warnings.append("Skill requires approval but has empty scope_definition")

        # Budget sanity check
        if manifest.budget_usd > 100:
            warnings.append(f"High budget_usd: {manifest.budget_usd}")

        # Duration sanity check
        if manifest.max_duration_ms > 600000:
            warnings.append(f"Long max_duration_ms: {manifest.max_duration_ms}ms")

        return ValidationResult(
            valid=len(errors) == 0,
            errors=errors,
            warnings=warnings,
        )

    def validate_source_code(self, source_code: str | None) -> ValidationResult:
        """Validate skill source code for dangerous patterns."""
        errors = []
        warnings = []

        if not source_code:
            return ValidationResult(valid=True, errors=[], warnings=[])

        for pattern in DANGEROUS_PATTERNS:
            if re.search(pattern, source_code):
                errors.append(f"Dangerous pattern detected: {pattern}")

        # Check for network access attempts
        if re.search(r"(socket|urllib|requests|httpx|aiohttp)", source_code):
            warnings.append("Network access detected in source code")

        return ValidationResult(
            valid=len(errors) == 0,
            errors=errors,
            warnings=warnings,
        )

    def validate_skill_complete(
        self,
        manifest: SkillManifest,
        source_code: str | None = None,
    ) -> ValidationResult:
        """Complete validation of skill manifest and source."""
        manifest_result = self.validate_manifest(manifest)
        source_result = self.validate_source_code(source_code)

        return ValidationResult(
            valid=manifest_result.valid and source_result.valid,
            errors=manifest_result.errors + source_result.errors,
            warnings=manifest_result.warnings + source_result.warnings,
        )


# Global validator instance
skill_validator = SkillValidator()


# ============================================================================
# Activation Logic
# ============================================================================

from regis.db.models import Skill
from regis.db.session import session_scope
from sqlalchemy import select, update


class SkillActivator:
    """Manages skill activation/deactivation and runtime availability."""

    @staticmethod
    async def can_activate(skill: Skill) -> tuple[bool, str | None]:
        """Check if skill can be activated."""
        if skill.status != SkillStatus.APPROVED:
            return False, f"Skill status is {skill.status.value}, must be APPROVED"
        if skill.deprecated_at:
            return False, "Skill is deprecated"
        return True, None

    @staticmethod
    async def activate_skill(skill_id: str, project_id: str) -> bool:
        """Activate a skill (make it available for execution)."""
        async with session_scope() as session:
            result = await session.execute(
                select(Skill).where(Skill.id == skill_id, Skill.project_id == project_id)
            )
            skill = result.scalar_one_or_none()
            if not skill:
                return False

            can_activate, reason = await SkillActivator.can_activate(skill)
            if not can_activate:
                return False

            # In this model, APPROVED = active. No separate active flag needed.
            # But we could add an 'is_active' field if needed.
            return True

    @staticmethod
    async def deactivate_skill(skill_id: str, project_id: str, reason: str) -> bool:
        """Deactivate a skill (mark as deprecated)."""
        from datetime import datetime, timezone

        async with session_scope() as session:
            result = await session.execute(
                select(Skill).where(Skill.id == skill_id, Skill.project_id == project_id)
            )
            skill = result.scalar_one_or_none()
            if not skill:
                return False

            if skill.status != SkillStatus.APPROVED:
                return False

            skill.status = SkillStatus.DEPRECATED
            skill.deprecated_at = datetime.now(timezone.utc)
            skill.deprecation_reason = reason
            await session.commit()
            return True

    @staticmethod
    async def get_active_skills(project_id: str, category: SkillCategory | None = None) -> list[Skill]:
        """Get all active (approved, not deprecated) skills for a project."""
        async with session_scope() as session:
            query = select(Skill).where(
                Skill.project_id == project_id,
                Skill.status == SkillStatus.APPROVED,
            )
            if category:
                query = query.where(Skill.category == category)

            result = await session.execute(query)
            return list(result.scalars().all())

    @staticmethod
    async def check_skill_permission(
        skill: Skill,
        user_scopes: list[str],
    ) -> tuple[bool, str | None]:
        """Check if user has required scopes to execute skill."""
        required_perms = skill.manifest.get("scope_definition", {}).get("permissions", [])
        if not required_perms:
            return True, None

        for perm in required_perms:
            if perm not in user_scopes:
                return False, f"Missing required permission: {perm}"
        return True, None


skill_activator = SkillActivator()