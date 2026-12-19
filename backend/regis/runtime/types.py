"""Shared types for runtime modules.

This module contains types that are shared between skills.py and skill_validation.py
to avoid circular imports.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from regis.db.models import SkillCategory


@dataclass
class SkillManifest:
    """Skill manifest definition."""

    name: str
    version: str
    category: SkillCategory
    description: str
    parameters: dict[str, Any]
    returns: dict[str, Any]
    examples: list[dict[str, Any]] = field(default_factory=list)
    requires_approval: bool = False
    scope_definition: dict[str, Any] = field(default_factory=dict)
    allowed_tools: list[str] = field(default_factory=list)
    max_duration_ms: int = 300000
    max_tokens: int = 4096
    budget_usd: float = 1.0


__all__ = ["SkillManifest"]