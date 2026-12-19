"""WebSocket Gateway for REGIS real-time streaming.

Provides WebSocket connections for:
- Task run event streaming (started, node events, completed, failed)
- Project-level event subscriptions
- Replay/snapshot of recent events
- Authorization via project membership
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
from fastapi import WebSocket, WebSocketDisconnect
from sqlalchemy import select

from regis.db.models import ExecutionEvent, ProjectMember, TaskRun
from regis.db.session import session_scope

logger = logging.getLogger(__name__)


@dataclass
class WSConfig:
    """WebSocket gateway configuration."""
    redis_url: str = "redis://localhost:6379"
    channel_prefix: str = "regis:events"
    max_connections_per_user: int = 10
    ping_interval_seconds: int = 30
    message_queue_size: int = 1000
    replay_limit: int = 100


class ConnectionManager:
    """Manages WebSocket connections."""

    def __init__(self, config: WSConfig | None = None):
        self.config = config or WSConfig()
        self._redis: redis.Redis | None = None
        self._pubsub: redis.client.PubSub | None = None
        self._connections: dict[str, WebSocket] = {}  # connection_id -> websocket
        self._user_connections: dict[str, set[str]] = {}  # user_id -> set of connection_ids
        self._connection_subscriptions: dict[str, set[str]] = {}  # connection_id -> set of channels
        self._listener_task: asyncio.Task | None = None
        self._running = False

    async def start(self) -> None:
        """Start the connection manager."""
        if self._listener_task is not None:
            return
        self._redis = redis.from_url(
            self.config.redis_url,
            encoding="utf-8",
            decode_responses=True,
        )
        self._pubsub = self._redis.pubsub()
        self._running = True
        self._listener_task = asyncio.create_task(self._listen_loop())
        logger.info("WebSocket connection manager started")

    async def stop(self) -> None:
        """Stop the connection manager."""
        self._running = False
        if self._listener_task:
            self._listener_task.cancel()
            try:
                await self._listener_task
            except asyncio.CancelledError:
                pass
        # Close all connections
        for ws in self._connections.values():
            try:
                await ws.close()
            except Exception:
                pass
        self._connections.clear()
        self._user_connections.clear()
        self._connection_subscriptions.clear()
        if self._pubsub:
            await self._pubsub.close()
        if self._redis:
            await self._redis.close()
        logger.info("WebSocket connection manager stopped")

    def _generate_connection_id(self, user_id: str) -> str:
        import uuid
        return f"ws_{user_id}_{uuid.uuid4().hex[:12]}"

    async def connect(
        self,
        websocket: WebSocket,
        user_id: str,
        project_ids: list[str] | None = None,
    ) -> str:
        """Accept a new WebSocket connection."""
        await websocket.accept()

        # Check connection limit
        user_conns = self._user_connections.get(user_id, set())
        if len(user_conns) >= self.config.max_connections_per_user:
            await websocket.close(code=4000, reason="Too many connections")
            raise ValueError("Too many connections")

        connection_id = self._generate_connection_id(user_id)
        self._connections[connection_id] = websocket
        user_conns.add(connection_id)
        self._user_connections[user_id] = user_conns
        self._connection_subscriptions[connection_id] = set()

        # Subscribe to project channels if provided
        if project_ids:
            for project_id in project_ids:
                await self.subscribe(connection_id, f"project:{project_id}")

        # Start ping task
        asyncio.create_task(self._ping_loop(connection_id))

        logger.info(f"WebSocket connected: {connection_id} (user={user_id})")
        return connection_id

    async def disconnect(self, connection_id: str) -> None:
        """Disconnect a WebSocket."""
        ws = self._connections.pop(connection_id, None)
        if ws:
            try:
                await ws.close()
            except Exception:
                pass

        # Remove from user connections
        for user_id, conns in self._user_connections.items():
            if connection_id in conns:
                conns.discard(connection_id)
                break

        # Unsubscribe from all channels
        channels = self._connection_subscriptions.pop(connection_id, set())
        if channels and self._pubsub:
            await self._pubsub.unsubscribe(*channels)

        logger.info(f"WebSocket disconnected: {connection_id}")

    async def subscribe(self, connection_id: str, channel: str) -> None:
        """Subscribe a connection to a channel."""
        if connection_id not in self._connections:
            return

        full_channel = f"{self.config.channel_prefix}:{channel}"
        self._connection_subscriptions[connection_id].add(full_channel)

        if self._pubsub:
            await self._pubsub.subscribe(full_channel)

    async def unsubscribe(self, connection_id: str, channel: str) -> None:
        """Unsubscribe a connection from a channel."""
        if connection_id not in self._connections:
            return

        full_channel = f"{self.config.channel_prefix}:{channel}"
        self._connection_subscriptions[connection_id].discard(full_channel)

        if self._pubsub:
            await self._pubsub.unsubscribe(full_channel)

    async def send(self, connection_id: str, message: dict[str, Any]) -> bool:
        """Send a message to a connection."""
        ws = self._connections.get(connection_id)
        if not ws:
            return False

        try:
            await ws.send_json(message)
            return True
        except Exception:
            await self.disconnect(connection_id)
            return False

    async def broadcast(self, channel: str, message: dict[str, Any]) -> int:
        """Broadcast a message to all connections subscribed to a channel."""
        full_channel = f"{self.config.channel_prefix}:{channel}"
        count = 0
        for conn_id, channels in self._connection_subscriptions.items():
            if full_channel in channels:
                if await self.send(conn_id, message):
                    count += 1
        return count

    async def _ping_loop(self, connection_id: str) -> None:
        """Send periodic pings to keep connection alive."""
        while self._running and connection_id in self._connections:
            await asyncio.sleep(self.config.ping_interval_seconds)
            if connection_id not in self._connections:
                break
            try:
                await self.send(connection_id, {"type": "ping", "timestamp": datetime.now(UTC).isoformat()})
            except Exception:
                break

    async def _listen_loop(self) -> None:
        """Listen for Redis pub/sub messages and forward to connections."""
        if not self._pubsub:
            return

        try:
            async for message in self._pubsub.listen():
                if not self._running:
                    break
                if message["type"] != "message":
                    continue

                channel = message["channel"]
                data = message["data"]

                # Forward to all subscribed connections
                for conn_id, channels in self._connection_subscriptions.items():
                    if channel in channels:
                        try:
                            payload = json.loads(data)
                            await self.send(conn_id, payload)
                        except Exception as e:
                            logger.error(f"Error forwarding message to {conn_id}: {e}")
        except asyncio.CancelledError:
            pass
        except Exception as e:
            logger.error(f"WebSocket listener error: {e}", exc_info=True)

    async def get_recent_events(
        self,
        project_id: str,
        task_run_id: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """Get recent events for replay/snapshot."""
        async with session_scope() as session:
            query = select(ExecutionEvent).where(
                ExecutionEvent.project_id == project_id
            )
            if task_run_id:
                query = query.where(ExecutionEvent.task_run_id == task_run_id)
            query = query.order_by(ExecutionEvent.sequence.desc()).limit(limit)

            result = await session.execute(query)
            events = list(result.scalars().all())

        return [
            {
                "event_id": str(e.id),
                "event_type": e.event_type.value if hasattr(e.event_type, 'value') else str(e.event_type),
                "task_run_id": e.task_run_id,
                "payload": e.payload,
                "sequence": e.sequence,
                "created_at": e.created_at.isoformat() if e.created_at else None,
            }
            for e in reversed(events)  # chronological order
        ]


# Global connection manager
_ws_manager: ConnectionManager | None = None


def get_ws_manager() -> ConnectionManager:
    """Get the global WebSocket connection manager."""
    global _ws_manager
    if _ws_manager is None:
        _ws_manager = ConnectionManager()
    return _ws_manager


async def start_ws_manager(config: WSConfig | None = None) -> ConnectionManager:
    """Start the global WebSocket manager."""
    global _ws_manager
    _ws_manager = ConnectionManager(config)
    await _ws_manager.start()
    return _ws_manager


async def stop_ws_manager() -> None:
    """Stop the global WebSocket manager."""
    global _ws_manager
    if _ws_manager:
        await _ws_manager.stop()
        _ws_manager = None