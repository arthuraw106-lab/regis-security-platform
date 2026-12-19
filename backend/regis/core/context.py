"""Project-scoped request context (doc 12 §5, doc 08 §5).

Carries the authenticated project_id, user_id, roles, scopes, and budget
through the async call chain without thread-locals. Immutable — every
mutation returns a new instance so contextvars never need locks.
"""

from __future__ import annotations

import contextvars
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Annotated

from pydantic import BaseModel, Field

if TYPE_CHECKING:
    from uuid import UUID


class ProjectContext(BaseModel, frozen=True):
    """Immutable request scope. Pass via contextvars in FastAPI deps."""

    project_id: UUID
    user_id: UUID
    roles: frozenset[str] = frozenset()
    scopes: frozenset[str] = frozenset()
    budget_usd: float | None = None
    budget_used_usd: float = 0.0
    correlation_id: str = ""
    idempotency_key: str | None = None

    @property
    def remaining_budget(self) -> float | None:
        if self.budget_usd is None:
            return None
        return max(0.0, self.budget_usd - self.budget_used_usd)

    def can(self, scope: str) -> bool:
        return scope in self.scopes or "admin" in self.roles

    def with_budget_spent(self, amount: float) -> ProjectContext:
        return replace(self, budget_used_usd=self.budget_used_usd + amount)

    def with_correlation_id(self, cid: str) -> ProjectContext:
        return replace(self, correlation_id=cid)

    def with_idempotency_key(self, key: str | None) -> ProjectContext:
        return replace(self, idempotency_key=key)


# contextvar holder for the current request
_current: contextvars.ContextVar[ProjectContext | None] = contextvars.ContextVar(
    "regis_project_context", default=None
)


def get_context() -> ProjectContext | None:
    """Return current request context or None outside a request."""
    return _current.get()


def set_context(ctx: ProjectContext | None) -> contextvars.Token[ProjectContext | None]:
    """Bind context for the current async task. Returns token for reset."""
    return _current.set(ctx)


def reset_context(token: contextvars.Token[ProjectContext | None]) -> None:
    _current.reset(token)


@dataclass(slots=True, frozen=True)
class ScopeCheck:
    """Dependency-style scope guard for FastAPI routes."""

    required: Annotated[str, Field(min_length=1)]

    def __call__(self, ctx: ProjectContext | None = None) -> ProjectContext:
        if ctx is None:
            from regis.core.errors import UnauthenticatedError

            raise UnauthenticatedError("Missing project context")
        if not ctx.can(self.required):
            from regis.core.errors import ScopeViolationError

            raise ScopeViolationError(
                f"Scope '{self.required}' required", detail=f"Required: {self.required}"
            )
        return ctx