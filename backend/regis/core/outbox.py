"""Outbox event publisher for reliable event delivery."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, UTC
from typing import Any
from dataclasses import dataclass

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from regis.db.models import OutboxEvent, Project, Webhook
from regis.db.session import session_scope

logger = logging.getLogger(__name__)


@dataclass
class DeliveryResult:
    """Result of a webhook delivery attempt."""

    success: bool
    status_code: int | None = None
    response_body: str | None = None
    error: str | None = None


class WebhookDelivery:
    """Handles webhook delivery with retry logic."""

    def __init__(
        self,
        max_retries: int = 5,
        base_delay: float = 1.0,
        max_delay: float = 300.0,
        timeout: float = 30.0,
    ):
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.timeout = timeout

    async def deliver(self, webhook: Webhook, payload: dict[str, Any], headers: dict[str, str]) -> DeliveryResult:
        """Deliver a webhook with exponential backoff retry."""
        import httpx

        url = webhook.url
        secret = webhook.secret

        # Prepare headers
        delivery_headers = {
            "Content-Type": "application/json",
            "User-Agent": "REGIS-Webhook/1.0",
            **headers,
        }

        # Add signature if secret configured
        if secret:
            import hmac
            import hashlib
            import json
            body = json.dumps(payload, separators=(",", ":"), sort_keys=True)
            signature = hmac.new(secret.encode(), body.encode(), hashlib.sha256).hexdigest()
            delivery_headers["X-REGIS-Signature"] = f"sha256={signature}"
            delivery_headers["X-REGIS-Timestamp"] = str(int(datetime.now(UTC).timestamp()))

        attempt = 0
        while attempt <= self.max_retries:
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    response = await client.post(
                        url,
                        json=payload,
                        headers=delivery_headers,
                    )

                if 200 <= response.status_code < 300:
                    return DeliveryResult(
                        success=True,
                        status_code=response.status_code,
                        response_body=response.text,
                    )

                # Retry on 5xx errors
                if 500 <= response.status_code < 600:
                    attempt += 1
                    if attempt > self.max_retries:
                        return DeliveryResult(
                            success=False,
                            status_code=response.status_code,
                            response_body=response.text,
                            error=f"Max retries exceeded: HTTP {response.status_code}",
                        )
                    delay = min(self.base_delay * (2 ** (attempt - 1)), self.max_delay)
                    await asyncio.sleep(delay)
                    continue

                # Don't retry on 4xx errors (except 429)
                if response.status_code == 429:
                    attempt += 1
                    if attempt > self.max_retries:
                        return DeliveryResult(
                            success=False,
                            status_code=response.status_code,
                            response_body=response.text,
                            error="Rate limited, max retries exceeded",
                        )
                    delay = min(self.base_delay * (2 ** (attempt - 1)), self.max_delay)
                    await asyncio.sleep(delay)
                    continue

                return DeliveryResult(
                    success=False,
                    status_code=response.status_code,
                    response_body=response.text,
                    error=f"Client error: HTTP {response.status_code}",
                )

            except httpx.TimeoutException:
                attempt += 1
                if attempt > self.max_retries:
                    return DeliveryResult(success=False, error="Timeout after max retries")
                delay = min(self.base_delay * (2 ** (attempt - 1)), self.max_delay)
                await asyncio.sleep(delay)
                continue

            except Exception as e:
                attempt += 1
                if attempt > self.max_retries:
                    return DeliveryResult(success=False, error=str(e))
                delay = min(self.base_delay * (2 ** (attempt - 1)), self.max_delay)
                await asyncio.sleep(delay)
                continue

        return DeliveryResult(success=False, error="Max retries exceeded")


class OutboxPublisher:
    """Processes outbox events and delivers them via webhooks."""

    def __init__(
        self,
        batch_size: int = 100,
        poll_interval: float = 5.0,
        webhook_delivery: WebhookDelivery | None = None,
    ):
        self.batch_size = batch_size
        self.poll_interval = poll_interval
        self.webhook_delivery = webhook_delivery or WebhookDelivery()
        self._running = False
        self._task: asyncio.Task | None = None

    async def start(self) -> None:
        """Start the outbox publisher background task."""
        if self._running:
            return
        self._running = True
        self._task = asyncio.create_task(self._run_loop())
        logger.info("Outbox publisher started")

    async def stop(self) -> None:
        """Stop the outbox publisher."""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("Outbox publisher stopped")

    async def _run_loop(self) -> None:
        """Main publisher loop."""
        while self._running:
            try:
                await self._process_batch()
            except Exception as e:
                logger.error(f"Outbox publisher error: {e}", exc_info=True)
            await asyncio.sleep(self.poll_interval)

    async def _process_batch(self) -> None:
        """Process a batch of unpublished events."""
        async with session_scope() as session:
            # Fetch unpublished events
            result = await session.execute(
                select(OutboxEvent)
                .where(OutboxEvent.published == False)  # noqa: E712
                .order_by(OutboxEvent.created_at)
                .limit(self.batch_size)
                .with_for_update(skip_locked=True)
            )
            events = list(result.scalars().all())

            if not events:
                return

            for event in events:
                try:
                    await self._deliver_event(session, event)
                except Exception as e:
                    logger.error(f"Failed to deliver event {event.id}: {e}")
                    # Increment retry count
                    event.retry_count += 1
                    event.last_error = str(e)
                    if event.retry_count >= 10:
                        # Mark as failed after 10 retries - could move to dead letter queue
                        logger.error(f"Event {event.id} exceeded max retries, giving up")

            await session.commit()

    async def _deliver_event(self, session: AsyncSession, event: OutboxEvent) -> None:
        """Deliver a single event to registered webhooks."""
        # Find webhooks for this project that match the event type
        result = await session.execute(
            select(Webhook).where(
                Webhook.project_id == event.project_id,
                Webhook.active == True,  # noqa: E712
            )
        )
        webhooks = list(result.scalars().all())

        if not webhooks:
            # No webhooks registered - mark as published (no delivery needed)
            event.published = True
            event.published_at = datetime.now(UTC)
            return

        # Deliver to all matching webhooks
        # For now, deliver to all webhooks; in production, filter by event_type
        all_success = True
        for webhook in webhooks:
            # Check if webhook subscribes to this event type
            subscribed_events = webhook.events or ["*"]
            if "*" not in subscribed_events and event.event_type not in subscribed_events:
                continue

            delivery_result = await self.webhook_delivery.deliver(webhook, event.payload, event.headers)

            if not delivery_result.success:
                all_success = False
                # Log delivery failure
                logger.warning(
                    f"Webhook delivery failed for event {event.id} to {webhook.url}: {delivery_result.error}"
                )
                # Could create a delivery log entry here

        if all_success:
            event.published = True
            event.published_at = datetime.now(UTC)
        # If some failed, leave unpublished for retry


async def publish_event(
    session: AsyncSession,
    project_id: str,
    aggregate_type: str,
    aggregate_id: str,
    event_type: str,
    payload: dict[str, Any],
    headers: dict[str, str] | None = None,
) -> OutboxEvent:
    """Publish an event to the outbox within a transaction."""
    event = OutboxEvent(
        project_id=project_id,
        aggregate_type=aggregate_type,
        aggregate_id=aggregate_id,
        event_type=event_type,
        payload=payload,
        headers=headers or {},
        published=False,
    )
    session.add(event)
    return event


# Global publisher instance
_outbox_publisher: OutboxPublisher | None = None


def get_outbox_publisher() -> OutboxPublisher:
    """Get or create the global outbox publisher."""
    global _outbox_publisher
    if _outbox_publisher is None:
        _outbox_publisher = OutboxPublisher()
    return _outbox_publisher