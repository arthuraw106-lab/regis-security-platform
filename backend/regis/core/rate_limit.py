"""Rate limiting middleware with token bucket algorithm."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from regis.core.config import get_settings
from regis.core.logging_setup import get_logger

if TYPE_CHECKING:
    from fastapi import Request, Response

logger = get_logger(__name__)


@dataclass(slots=True)
class TokenBucket:
    """Token bucket for rate limiting."""

    capacity: int
    refill_rate: float  # tokens per second
    tokens: float = field(init=False)
    last_refill: float = field(init=False)

    def __post_init__(self):
        self.tokens = float(self.capacity)
        self.last_refill = time.time()

    def consume(self, tokens: int = 1) -> bool:
        """Try to consume tokens. Returns True if successful."""
        self._refill()
        if self.tokens >= tokens:
            self.tokens -= tokens
            return True
        return False

    def _refill(self) -> None:
        now = time.time()
        elapsed = now - self.last_refill
        self.tokens = min(self.capacity, self.tokens + elapsed * self.refill_rate)
        self.last_refill = now

    def retry_after(self) -> float:
        """Seconds until next token available."""
        self._refill()
        if self.tokens >= 1:
            return 0.0
        return (1.0 - self.tokens) / self.refill_rate


class RateLimiter:
    """In-memory rate limiter with token buckets per key."""

    def __init__(
        self,
        default_capacity: int = 100,
        default_refill_rate: float = 10.0,  # 10 req/s
        cleanup_interval: int = 300,  # 5 minutes
    ):
        self._buckets: dict[str, TokenBucket] = {}
        self._default_capacity = default_capacity
        self._default_refill_rate = default_refill_rate
        self._cleanup_interval = cleanup_interval
        self._last_cleanup = time.time()

    def _get_bucket(self, key: str, capacity: int | None = None, refill_rate: float | None = None) -> TokenBucket:
        if key not in self._buckets:
            self._buckets[key] = TokenBucket(
                capacity=capacity or self._default_capacity,
                refill_rate=refill_rate or self._default_refill_rate,
            )
        return self._buckets[key]

    def check_limit(
        self,
        key: str,
        tokens: int = 1,
        capacity: int | None = None,
        refill_rate: float | None = None,
    ) -> tuple[bool, float]:
        """Check rate limit. Returns (allowed, retry_after_seconds)."""
        self._maybe_cleanup()
        bucket = self._get_bucket(key, capacity, refill_rate)
        allowed = bucket.consume(tokens)
        retry_after = bucket.retry_after() if not allowed else 0.0
        return allowed, retry_after

    def _maybe_cleanup(self) -> None:
        now = time.time()
        if now - self._last_cleanup > self._cleanup_interval:
            # Remove empty buckets
            self._buckets = {
                k: v for k, v in self._buckets.items()
                if v.tokens < v.capacity * 0.9 or (now - v.last_refill) < self._cleanup_interval
            }
            self._last_cleanup = now

    def reset(self, key: str) -> None:
        """Reset a specific key's bucket."""
        self._buckets.pop(key, None)

    def get_stats(self, key: str) -> dict | None:
        """Get bucket stats for monitoring."""
        bucket = self._buckets.get(key)
        if not bucket:
            return None
        bucket._refill()
        return {
            "capacity": bucket.capacity,
            "available_tokens": bucket.tokens,
            "refill_rate": bucket.refill_rate,
            "utilization": 1.0 - (bucket.tokens / bucket.capacity),
        }


# Global rate limiter instance
_rate_limiter: RateLimiter | None = None


def get_rate_limiter() -> RateLimiter:
    global _rate_limiter
    if _rate_limiter is None:
        settings = get_settings()
        _rate_limiter = RateLimiter(
            default_capacity=settings.rate_limit.default_capacity,
            default_refill_rate=settings.rate_limit.default_refill_rate,
        )
    return _rate_limiter


class RateLimitMiddleware(BaseHTTPMiddleware):
    """FastAPI middleware for rate limiting."""

    # Paths that bypass rate limiting
    EXEMPT_PATHS = {
        "/api/v1/health",
        "/api/v1/health/ready",
        "/api/v1/health/live",
        "/api/v1/auth/register",
        "/api/v1/auth/login",
        "/api/v1/auth/refresh",
        "/api/v1/docs",
        "/api/v1/redoc",
        "/api/v1/openapi.json",
    }

    def __init__(self, app, rate_limiter: RateLimiter | None = None):
        super().__init__(app)
        self.rate_limiter = rate_limiter or get_rate_limiter()
        self.settings = get_settings()

    def _get_limit_key(self, request: Request) -> str | None:
        """Extract rate limit key from request."""
        # Check for API key
        auth = request.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            return f"apikey:{auth[7:20]}"  # Use prefix for privacy

        x_api_key = request.headers.get("X-API-Key")
        if x_api_key:
            return f"apikey:{x_api_key[:20]}"

        # Fallback to IP
        client_ip = request.client.host if request.client else "unknown"
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            client_ip = forwarded.split(",")[0].strip()
        return f"ip:{client_ip}"

    def _get_limit_config(self, request: Request) -> tuple[int, float]:
        """Get capacity and refill rate for this request."""
        # API key requests get higher limits
        auth = request.headers.get("Authorization", "")
        if auth.startswith("Bearer ") or request.headers.get("X-API-Key"):
            return (
                self.settings.rate_limit.api_key_capacity,
                self.settings.rate_limit.api_key_refill_rate,
            )
        # Authenticated users
        if hasattr(request.state, "user") and request.state.user:
            return (
                self.settings.rate_limit.user_capacity,
                self.settings.rate_limit.user_refill_rate,
            )
        # Anonymous
        return (
            self.settings.rate_limit.anonymous_capacity,
            self.settings.rate_limit.anonymous_refill_rate,
        )

    async def dispatch(self, request: Request, call_next) -> Response:
        # Skip exempt paths
        if request.url.path in self.EXEMPT_PATHS:
            return await call_next(request)

        # Skip if rate limiting disabled
        if not self.settings.rate_limit.enabled:
            return await call_next(request)

        key = self._get_limit_key(request)
        if not key:
            return await call_next(request)

        capacity, refill_rate = self._get_limit_config(request)

        allowed, retry_after = self.rate_limiter.check_limit(
            key, capacity=capacity, refill_rate=refill_rate
        )

        if not allowed:
            logger.warning(
                "Rate limit exceeded",
                key=key,
                path=request.url.path,
                retry_after=retry_after,
            )
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Please slow down."},
                headers={
                    "Retry-After": str(int(retry_after) + 1),
                    "X-RateLimit-Limit": str(capacity),
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Reset": str(int(time.time() + retry_after)),
                },
            )

        # Add rate limit headers to response
        response = await call_next(request)
        bucket = self.rate_limiter._get_bucket(key, capacity, refill_rate)
        bucket._refill()

        response.headers["X-RateLimit-Limit"] = str(capacity)
        response.headers["X-RateLimit-Remaining"] = str(int(bucket.tokens))
        response.headers["X-RateLimit-Reset"] = str(int(time.time() + bucket.retry_after()))

        return response