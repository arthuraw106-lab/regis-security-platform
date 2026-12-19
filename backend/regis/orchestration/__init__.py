"""Orchestration module for REGIS.

Provides:
- Scheduler: Lease-based task run scheduling with fair queuing
- Reaper: Stale run detection and recovery
- Outbox Relay: Event publishing to Redis for real-time streaming
- WebSocket Gateway: Real-time event streaming to clients
"""
from __future__ import annotations

from regis.orchestration.outbox_relay import (
    OutboxRelay,
    OutboxRelayConfig,
    get_relay,
    start_relay,
    stop_relay,
)
from regis.orchestration.reaper import (
    Reaper,
    ReaperConfig,
    get_reaper,
    start_reaper,
    stop_reaper,
)
from regis.orchestration.scheduler import (
    Scheduler,
    SchedulerConfig,
    SchedulerPriority,
    get_scheduler,
    start_scheduler,
    stop_scheduler,
)
from regis.orchestration.ws_gateway import (
    ConnectionManager,
    WSConfig,
    get_ws_manager,
    start_ws_manager,
    stop_ws_manager,
)

__all__ = [
    # Scheduler
    "Scheduler",
    "SchedulerConfig",
    "SchedulerPriority",
    "get_scheduler",
    "start_scheduler",
    "stop_scheduler",
    # Reaper
    "Reaper",
    "ReaperConfig",
    "get_reaper",
    "start_reaper",
    "stop_reaper",
    # Outbox Relay
    "OutboxRelay",
    "OutboxRelayConfig",
    "get_relay",
    "start_relay",
    "stop_relay",
    # WebSocket Gateway
    "ConnectionManager",
    "WSConfig",
    "get_ws_manager",
    "start_ws_manager",
    "stop_ws_manager",
]