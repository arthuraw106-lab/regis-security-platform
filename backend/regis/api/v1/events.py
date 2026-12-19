"""WebSocket and Events API endpoints for real-time streaming."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect, WebSocketException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from regis.api.deps import CurrentUser, get_db, verify_project_access
from regis.db.models import ExecutionEvent, ProjectMember, TaskRun
from regis.orchestration import get_ws_manager

router = APIRouter(prefix="/projects/{project_id}", tags=["events"])


@router.websocket("/ws")
async def websocket_events(
    websocket: WebSocket,
    project_id: str,
    token: Annotated[str | None, Query()] = None,
    db: AsyncSession = Depends(get_db),
) -> None:
    """
    WebSocket endpoint for real-time event streaming.

    Connect with: ws://host/api/v1/projects/{project_id}/ws?token=<access_token>

    Messages:
    - {"type": "ping", "timestamp": "..."} - Server heartbeat
    - {"type": "event", "event": {...}} - Execution event
    - {"type": "subscribed", "channel": "..."} - Subscription confirmed
    - {"type": "error", "message": "..."} - Error message

    Client can send:
    - {"type": "subscribe", "channel": "project:{project_id}"} - Subscribe to channel
    - {"type": "unsubscribe", "channel": "..."} - Unsubscribe from channel
    - {"type": "ping"} - Heartbeat response
    """
    # Authenticate via token
    from regis.core.auth import decode_token
    from regis.core.config import get_settings

    settings = get_settings()
    user_id = None

    if token:
        try:
            payload = decode_token(token, settings.jwt_secret.get_secret_value())
            user_id = payload.get("sub")
        except Exception:
            pass

    if not user_id:
        # Try cookie or header auth
        auth_header = websocket.headers.get("authorization")
        if auth_header and auth_header.startswith("Bearer "):
            try:
                payload = decode_token(auth_header[7:], settings.jwt_secret.get_secret_value())
                user_id = payload.get("sub")
            except Exception:
                pass

    if not user_id:
        await websocket.close(code=4001, reason="Unauthorized")
        raise WebSocketException(code=4001, reason="Unauthorized")

    # Verify project access
    result = await db.execute(
        select(ProjectMember).where(
            ProjectMember.project_id == project_id,
            ProjectMember.user_id == user_id,
        )
    )
    member = result.scalar_one_or_none()
    if not member:
        await websocket.close(code=4003, reason="Forbidden")
        raise WebSocketException(code=4003, reason="Forbidden")

    # Connect to WebSocket manager
    ws_manager = get_ws_manager()
    connection_id = await ws_manager.connect(websocket, user_id, [project_id])

    try:
        # Send welcome message with recent events for replay
        recent_events = await ws_manager.get_recent_events(project_id, limit=50)
        await ws_manager.send(connection_id, {
            "type": "welcome",
            "connection_id": connection_id,
            "project_id": project_id,
            "recent_events": recent_events,
        })

        # Message loop
        while True:
            data = await websocket.receive_json()
            msg_type = data.get("type")

            if msg_type == "subscribe":
                channel = data.get("channel", "")
                if channel.startswith("project:") or channel.startswith("task_run:"):
                    await ws_manager.subscribe(connection_id, channel)
                    await ws_manager.send(connection_id, {
                        "type": "subscribed",
                        "channel": channel,
                    })
                else:
                    await ws_manager.send(connection_id, {
                        "type": "error",
                        "message": "Invalid channel format",
                    })

            elif msg_type == "unsubscribe":
                channel = data.get("channel", "")
                await ws_manager.unsubscribe(connection_id, channel)
                await ws_manager.send(connection_id, {
                    "type": "unsubscribed",
                    "channel": channel,
                })

            elif msg_type == "ping":
                await ws_manager.send(connection_id, {"type": "pong"})

            else:
                await ws_manager.send(connection_id, {
                    "type": "error",
                    "message": f"Unknown message type: {msg_type}",
                })

    except WebSocketDisconnect:
        pass
    except Exception as e:
        import logging
        logging.getLogger(__name__).error(f"WebSocket error: {e}", exc_info=True)
    finally:
        await ws_manager.disconnect(connection_id)


@router.get("/events")
async def list_events(
    project_id: str,
    current_user: CurrentUser,
    task_run_id: str | None = Query(None, description="Filter by task run ID"),
    event_type: str | None = Query(None, description="Filter by event type"),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    List execution events for a project (REST polling fallback).

    Supports filtering by task_run_id and event_type.
    """
    await verify_project_access(project_id, current_user, db)

    query = select(ExecutionEvent).where(ExecutionEvent.project_id == project_id)

    if task_run_id:
        query = query.where(ExecutionEvent.task_run_id == task_run_id)

    if event_type:
        query = query.where(ExecutionEvent.event_type == event_type)

    # Get total count
    from sqlalchemy import func
    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar_one()

    # Get events
    query = query.order_by(ExecutionEvent.sequence.desc()).offset(offset).limit(limit)
    result = await db.execute(query)
    events = list(result.scalars().all())

    return {
        "items": [
            {
                "event_id": str(e.id),
                "event_type": e.event_type.value if hasattr(e.event_type, 'value') else str(e.event_type),
                "task_run_id": e.task_run_id,
                "payload": e.payload,
                "sequence": e.sequence,
                "created_at": e.created_at.isoformat() if e.created_at else None,
            }
            for e in reversed(events)  # chronological order
        ],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get("/events/replay")
async def replay_events(
    project_id: str,
    current_user: CurrentUser,
    task_run_id: str = Query(..., description="Task run ID to replay"),
    limit: int = Query(200, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    Replay all events for a specific task run (for reconnection/sync).

    Returns events in chronological order.
    """
    await verify_project_access(project_id, current_user, db)

    # Verify task run belongs to project
    task_run = await db.get(TaskRun, task_run_id)
    if not task_run or task_run.project_id != project_id:
        raise WebSocketException(code=4004, reason="Task run not found")

    ws_manager = get_ws_manager()
    events = await ws_manager.get_recent_events(project_id, task_run_id=task_run_id, limit=limit)

    return {
        "task_run_id": task_run_id,
        "events": events,
    }


@router.get("/task-runs/{run_id}/events")
async def get_task_run_events(
    run_id: str,
    project_id: str,
    current_user: CurrentUser,
    limit: int = Query(100, ge=1, le=1000),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    Get events for a specific task run (REST endpoint).
    """
    await verify_project_access(project_id, current_user, db)

    task_run = await db.get(TaskRun, run_id)
    if not task_run or task_run.project_id != project_id:
        raise WebSocketException(code=4004, reason="Task run not found")

    ws_manager = get_ws_manager()
    events = await ws_manager.get_recent_events(project_id, task_run_id=run_id, limit=limit)

    return {
        "task_run_id": run_id,
        "events": events,
    }