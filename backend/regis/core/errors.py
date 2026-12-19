"""Error taxonomy (doc 18 §3, RFC 9457 problem details).

One hierarchy shared by API, workers and diagnostics. Every application error
maps to a stable `code` (doc 08 §1) and an HTTP status. Raw exceptions never
leak to clients.
"""

from __future__ import annotations

from typing import Any

# Stable API error codes (doc 08 §1) — single source of truth for code <-> status.
ERROR_CODES: dict[str, int] = {
    "unauthenticated": 401,
    "forbidden": 403,
    "not_found": 404,
    "validation_failed": 422,
    "conflict": 409,
    "idempotency_conflict": 409,
    "precondition_failed": 412,
    "rate_limited": 429,
    "scope_violation": 403,
    "approval_required": 428,
    "budget_exhausted": 402,
    "state_conflict": 409,
    "provider_error": 502,
    "internal_error": 500,
}


class RegisError(Exception):
    """Base application error. `code` must exist in ERROR_CODES."""

    code: str = "internal_error"

    def __init__(
        self,
        message: str = "",
        *,
        detail: str | None = None,
        field_errors: list[dict[str, str]] | None = None,
        context: dict[str, Any] | None = None,
        retryable: bool = False,
    ) -> None:
        super().__init__(message or self.code)
        self.message = message or self.code
        self.detail = detail
        self.field_errors = field_errors
        self.context = context or {}
        self.retryable = retryable

    @property
    def http_status(self) -> int:
        return ERROR_CODES.get(self.code, 500)

    def to_problem(self, request_id: str | None = None) -> dict[str, Any]:
        """RFC 9457 problem+json body (doc 08 §1)."""
        body: dict[str, Any] = {
            "type": f"https://regis.local/errors/{self.code}",
            "title": self.message,
            "status": self.http_status,
            "code": self.code,
        }
        if self.detail:
            body["detail"] = self.detail
        if request_id:
            body["requestId"] = request_id
        if self.field_errors:
            body["errors"] = self.field_errors
        return body


class UnauthenticatedError(RegisError):
    code = "unauthenticated"


class ForbiddenError(RegisError):
    code = "forbidden"


class NotFoundError(RegisError):
    code = "not_found"


class ValidationError(RegisError):
    code = "validation_failed"


class ConflictError(RegisError):
    code = "conflict"


class IdempotencyConflictError(RegisError):
    code = "idempotency_conflict"


class PreconditionFailedError(RegisError):
    code = "precondition_failed"


class RateLimitedError(RegisError):
    code = "rate_limited"


class ScopeViolationError(RegisError):
    """Operation outside the approved project scope (doc 12 §5)."""

    code = "scope_violation"


class ApprovalRequiredError(RegisError):
    code = "approval_required"


class BudgetExhaustedError(RegisError):
    code = "budget_exhausted"


class StateConflictError(RegisError):
    code = "state_conflict"


class ProviderError(RegisError):
    code = "provider_error"

    def __init__(self, message: str = "", *, provider: str | None = None, **kw: Any) -> None:
        super().__init__(message, **kw)
        if provider:
            self.context["provider"] = provider


class InternalError(RegisError):
    code = "internal_error"
