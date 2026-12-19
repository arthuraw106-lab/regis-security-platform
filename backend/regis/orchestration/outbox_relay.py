"""Outbox Relay for REGIS orchestration.

Publishes outbox events to Redis/message bus for real-time streaming.
Supports at-least-once delivery with idempotency.
"""
from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import redis.asyncio as redis
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from regis.db.models import OutboxEvent
from regis.db.session import session_scope

logger = logging.getLogger(__name__)


@dataclass
class OutboxRelayConfig:
    """Outbox relay configuration."""
    redis_url: str = "redis://localhost:6379"
    channel_prefix: str = "regis:events"
    batch_size: int = 100
    poll_interval_seconds: float = 1.0
    max_retries: int = 5
    retry_backoff_seconds: float = 2.0
    publish_timeout_seconds: float = 5.0


class OutboxRelay:
    """Relays outbox events to Redis pub/sub."""

    def __init__(self, config: OutboxRelayConfig | None = None):
        self.config = config or OutboxRelayConfig()
        self._redis: redis.Redis | None = None
        self._running = False
        self._relay_task: asyncio.Task | None = None

    async def start(self) -> None:
        """Start the relay."""
        if self._relay_task is not None:
            return
        self._redis = redis.from_url(
            self.config.redis_url,
            encoding="utf-8",
            decode_responses=True,
        )
        self._running = True
        self._relay_task = asyncio.create_task(self._relay_loop())
        logger.info("Outbox relay started")

    async def stop(self, wait: bool = True) -> None:
        """Stop the relay."""
        self._running = False
        if self._relay_task:
            self._relay_task.cancel()
            if wait:
                try:
                    await self._relay_task
                except asyncio.CancelledError:
                    pass
        if self._redis:
            await self._redis.close()
            self._redis = None
        logger.info("Outbox relay stopped")

    async def _relay_loop(self) -> None:
        """Main relay loop."""
        while self._running:
            try:
                await self._process_batch()
            except Exception as e:
                logger.error(f"Outbox relay error: {e}", exc_info=True)
            await asyncio.sleep(self.config.poll_interval_seconds)

    async def _process_batch(self) -> None:
        """Process a batch of unpublished outbox events."""
        async with session_scope() as session:
            # Get unpublished events ordered by created_at
            result = await session.execute(
                select(OutboxEvent)
                .where(OutboxEvent.published_at.is_(None))
                .order_by(OutboxEvent.created_at)
                .limit(self.config.batch_size)
            )
            events = list(result.scalars().all())

        if not events:
            return

        for event in events:
            try:
                await self._publish_event(event)
                await self._mark_published(event.id)
            except Exception as e:
                logger.error(f"Failed to publish event {event.id}: {e}")
                await self._increment_retry(event.id)
                # Continue with other events

    async def _publish_event(self, event: OutboxEvent) -> None:
        """Publish a single event to Redis."""
        if not self._redis:
            raise RuntimeError("Redis not connected")

        channel = f"{self.config.channel_prefix}:{event.aggregate_type}:{event.aggregate_id}"
        payload = {
            "event_id": str(event.id),
            "event_type": event.event_type,
            "aggregate_type": event.aggregate_type,
            "aggregate_id": event.aggregate_id,
            "project_id": event.project_id,
            "payload": event.payload,
            "created_at": event.created_at.isoformat() if event.created_at else None,
        }

        # Publish to channel
        await asyncio.wait_for(
            self._redis.publish(channel, json.dumps(payload)),
            timeout=self.config.publish_timeout_seconds,
        )

        # Also publish to project-wide channel for subscriptions
        project_channel = f"{self.config.channel_prefix}:project:{event.project_id}"
        await asyncio.wait_for(
            self._redis.publish(project_channel, json.dumps(payload)),
            timeout=self.config.publish_timeout_seconds,
        )

        logger.debug(f"Published event {event.id} to {channel}")

    async def _mark_published(self, event_id: UUID) -> None:
        """Mark event as published."""
        async with session_scope() as session:
            await session.execute(
                update(OutboxEvent)
                .where(OutboxEvent.id == event_id)
                .values(published_at=datetime.now(UTC))
            )
            await session.commit()

    async def _increment_retry(self, event_id: UUID) -> None:
        """Increment retry count for failed event."""
        async with session_scope() as session:
            await session.execute(
                update(OutboxEvent)
                .where(OutboxEvent.id == event_id)
                .values(retry_count=OutboxEvent.retry_count + 1)
            )
            await session.commit()


# Global relay instance
_relay: OutboxRelay | None = None


def get_relay() -> OutboxRelay:
    """Get the global outbox relay instance."""
    global _relay
    if _relay is None:
        _relay = OutboxRelay()
    return _relay


async def start_relay(config: OutboxRelayConfig | None = None) -> OutboxRelay:
    """Start the global outbox relay."""
    global _relay
    _relay = OutboxRelay(config)
    await _relay.start()
    return _relay


async def stop_relay() -> None:
    """Stop the global outbox relay."""
    global _relay
    if _relay:
        await _relay.stop()
        _relay = None