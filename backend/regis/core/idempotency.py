"""Idempotency keys with replay (doc 08 §5, doc 18 §3).

- Keys are client-supplied, stored with hash(index) for O(1) lookup
- Response cached for 24h (configurable) with status + body
- Replay returns cached response with `Idempotency-Replay: true` header
- Race-safe via DB unique constraint on (project_id, idempotency_key)
"""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from sqlalchemy import select

from regis.core.errors import IdempotencyConflictError
from regis.db.models import IdempotencyKey  # created later

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession


@dataclass(slots=True, frozen=True)
class IdempotencyRecord:
    key_hash: str
    project_id: str
    request_hash: str  # hash of method+path+body for safety
    status_code: int
    response_body: dict[str, Any]
    created_at: float
    expires_at: float


DEFAULT_TTL_SECONDS = 24 * 60 * 60  # 24h


def _hash_key(key: str) -> str:
    """SHA256 truncated for storage/index."""
    return hashlib.sha256(key.encode()).hexdigest()[:32]


def _hash_request(method: str, path: str, body: bytes | str | None) -> str:
    """Hash request for replay safety (detect changed payload)."""
    h = hashlib.sha256()
    h.update(method.upper().encode())
    h.update(b"|")
    h.update(path.encode())
    h.update(b"|")
    if body:
        if isinstance(body, str):
            body = body.encode()
        h.update(body)
    return h.hexdigest()[:32]


async def check_idempotency(
    session: AsyncSession,
    project_id: str,
    idempotency_key: str,
    method: str,
    path: str,
    body: bytes | str | None,
) -> IdempotencyRecord | None:
    """Check if key exists and matches request. Returns record if replay, None if new."""
    key_hash = _hash_key(idempotency_key)
    request_hash = _hash_request(method, path, body)

    stmt = select(IdempotencyKey).where(
        IdempotencyKey.key_hash == key_hash,
        IdempotencyKey.project_id == project_id,
    )
    result = await session.execute(stmt)
    record = result.scalar_one_or_none()

    if record is None:
        return None

    # Expired?
    if record.expires_at < time.time():
        await session.delete(record)
        await session.commit()
        return None

    # Request hash mismatch = conflict (same key, different request)
    if record.request_hash != request_hash:
        raise IdempotencyConflictError(
            "Idempotency key reused with different request",
            detail="The same idempotency key was used with a different request payload",
        )

    return IdempotencyRecord(
        key_hash=record.key_hash,
        project_id=record.project_id,
        request_hash=record.request_hash,
        status_code=record.status_code,
        response_body=record.response_body,
        created_at=record.created_at,
        expires_at=record.expires_at,
    )


async def store_idempotency(
    session: AsyncSession,
    project_id: str,
    idempotency_key: str,
    method: str,
    path: str,
    body: bytes | str | None,
    status_code: int,
    response_body: dict[str, Any],
    ttl_seconds: int = DEFAULT_TTL_SECONDS,
) -> IdempotencyRecord:
    """Store idempotency record after successful response."""
    now = time.time()
    record = IdempotencyKey(
        key_hash=_hash_key(idempotency_key),
        project_id=project_id,
        request_hash=_hash_request(method, path, body),
        status_code=status_code,
        response_body=response_body,
        created_at=now,
        expires_at=now + ttl_seconds,
    )
    session.add(record)
    await session.commit()
    await session.refresh(record)

    return IdempotencyRecord(
        key_hash=record.key_hash,
        project_id=record.project_id,
        request_hash=record.request_hash,
        status_code=record.status_code,
        response_body=record.response_body,
        created_at=record.created_at,
        expires_at=record.expires_at,
    )


class IdempotencyMiddleware:
    """FastAPI middleware for automatic idempotency handling."""

    def __init__(self, app, *, header_name: str = "Idempotency-Key", ttl_seconds: int = DEFAULT_TTL_SECONDS):
        self.app = app
        self.header_name = header_name
        self.ttl_seconds = ttl_seconds

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # Only apply to mutating methods
        method = scope["method"]
        if method not in ("POST", "PUT", "PATCH", "DELETE"):
            await self.app(scope, receive, send)
            return

        # Extract idempotency key
        headers = dict(scope.get("headers", []))
        key = headers.get(self.header_name.lower().encode(), b"").decode()
        if not key:
            await self.app(scope, receive, send)
            return

        # We need access to session and project_id — done in route deps instead
        # This middleware just passes the key via scope for the route to use
        scope["regis_idempotency_key"] = key
        await self.app(scope, receive, send)