"""Audit logging middleware for automatic request/response logging."""

from __future__ import annotations

import time
from typing import Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import StreamingResponse

from regis.db.session import UnitOfWork
from regis.services import create_audit_log


class AuditLoggingMiddleware(BaseHTTPMiddleware):
    """Middleware to automatically log API requests as audit events."""

    # Paths to skip audit logging (health checks, metrics, etc.)
    SKIP_PATHS = {
        "/health",
        "/ready",
        "/metrics",
        "/favicon.ico",
        "/openapi.json",
        "/docs",
        "/redoc",
    }

    # Actions that should not be logged (to avoid noise)
    SKIP_ACTIONS = {
        "OPTIONS",
        "HEAD",
    }

    def __init__(self, app, *, excluded_paths: set[str] | None = None):
        super().__init__(app)
        self.excluded_paths = excluded_paths or set()

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Skip if path is excluded
        if request.url.path in self.SKIP_PATHS or request.url.path in self.excluded_paths:
            return await call_next(request)

        if request.method in self.SKIP_ACTIONS:
            return await call_next(request)

        # Skip websocket and other non-HTTP requests
        if request.scope.get("type") != "http":
            return await call_next(request)

        start_time = time.time()
        client_ip = self._get_client_ip(request)
        user_agent = request.headers.get("user-agent", "")

        # Process request
        response = await call_next(request)

        # Calculate latency
        latency_ms = int((time.time() - start_time) * 1000)

        # Determine project_id and user_id from request state (set by auth middleware)
        project_id = getattr(request.state, "project_id", None)
        user_id = getattr(request.state, "user_id", None)
        api_key_id = getattr(request.state, "api_key_id", None)

        # Determine action from method and path
        action = self._get_action(request.method, request.url.path)

        # Skip logging for successful GET requests to list endpoints (optional, to reduce noise)
        # Uncomment if you want to reduce audit log volume
        # if request.method == "GET" and response.status_code == 200:
        #     return response

        # Create audit log entry
        try:
            async with UnitOfWork() as uow:
                await create_audit_log(
                    uow,
                    action=action,
                    project_id=project_id,
                    user_id=user_id,
                    resource_type=self._get_resource_type(request.url.path),
                    resource_id=self._get_resource_id(request.url.path),
                    details={
                        "method": request.method,
                        "path": request.url.path,
                        "query_params": dict(request.query_params),
                        "status_code": response.status_code,
                        "latency_ms": latency_ms,
                        "api_key_id": str(api_key_id) if api_key_id else None,
                    },
                    ip_address=client_ip,
                    user_agent=user_agent,
                )
        except Exception:
            # Don't let audit logging failures affect the response
            import logging

            logger = logging.getLogger("regis.audit")
            logger.exception("Failed to create audit log")

        return response

    def _get_client_ip(self, request: Request) -> str:
        """Extract client IP from request."""
        # Check X-Forwarded-For header (for proxied requests)
        forwarded_for = request.headers.get("x-forwarded-for")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()

        # Check X-Real-IP header
        real_ip = request.headers.get("x-real-ip")
        if real_ip:
            return real_ip

        # Fall back to client host
        if request.client:
            return request.client.host

        return "unknown"

    def _get_action(self, method: str, path: str) -> str:
        """Generate action name from method and path."""
        # Normalize path for action naming
        # e.g., POST /api/v1/projects -> "project.create"
        #       GET /api/v1/projects/123 -> "project.read"
        path_parts = [p for p in path.split("/") if p]

        # Remove api version prefix
        if path_parts and path_parts[0] in ("api", "v1"):
            path_parts = path_parts[1:]

        if not path_parts:
            return f"{method.lower()}.root"

        resource = path_parts[0].rstrip("s")  # plural to singular

        # Check for specific patterns
        if len(path_parts) > 1 and path_parts[1] not in ("stream", "completions", "models"):
            # Has resource ID - likely read/update/delete single resource
            if method == "GET":
                return f"{resource}.read"
            elif method in ("PATCH", "PUT"):
                return f"{resource}.update"
            elif method == "DELETE":
                return f"{resource}.delete"
            else:
                return f"{resource}.{method.lower()}"
        else:
            # Collection endpoint
            if method == "GET":
                return f"{resource}.list"
            elif method == "POST":
                if "completions" in path:
                    return "chat.completion"
                elif "stream" in path:
                    return "chat.completion_stream"
                return f"{resource}.create"
            else:
                return f"{resource}.{method.lower()}"

    def _get_resource_type(self, path: str) -> str | None:
        """Extract resource type from path."""
        path_parts = [p for p in path.split("/") if p]
        if path_parts and path_parts[0] in ("api", "v1"):
            path_parts = path_parts[1:]
        if path_parts:
            return path_parts[0].rstrip("s")
        return None

    def _get_resource_id(self, path: str) -> str | None:
        """Extract resource ID from path if present."""
        path_parts = [p for p in path.split("/") if p]
        if path_parts and path_parts[0] in ("api", "v1"):
            path_parts = path_parts[1:]
        if len(path_parts) > 1:
            # Second part might be an ID (if not a known sub-resource)
            sub_resource = path_parts[1]
            if sub_resource not in (
                "stream",
                "completions",
                "models",
                "members",
                "keys",
                "usage",
                "scopes",
                "audit-logs",
            ):
                return sub_resource
        return None