"use client";

import { useEffect, useRef, useCallback, useState } from "react";
import { getAccessToken } from "@/api";
import { useRealtimeStore } from "@/stores/realtime-store";
import type { TaskRun, PlanNode, Attempt, Notification } from "@/stores/realtime-store";

export type RealtimeEventType =
  | "task.created" | "task.updated" | "task.deleted"
  | "task_run.created" | "task_run.started" | "task_run.completed" | "task_run.failed" | "task_run.cancelled" | "task_run.paused" | "task_run.resumed"
  | "node.started" | "node.completed" | "node.failed"
  | "attempt.started" | "attempt.completed" | "attempt.failed"
  | "approval.needed" | "approval.granted" | "approval.denied"
  | "notification.created";

export interface RealtimeEvent {
  event_type: RealtimeEventType;
  project_id: string;
  task_run_id?: string;
  node_id?: string;
  attempt_id?: string;
  payload: Record<string, unknown>;
  sequence: number;
  timestamp: string;
}

// Backend WebSocket message types
interface WsWelcomeMessage {
  type: "welcome";
  connection_id: string;
  project_id: string;
  recent_events: RealtimeEvent[];
}

interface WsEventMessage {
  type: "event";
  event: RealtimeEvent;
}

interface WsSubscribedMessage {
  type: "subscribed";
  channel: string;
}

interface WsUnsubscribedMessage {
  type: "unsubscribed";
  channel: string;
}

interface WsErrorMessage {
  type: "error";
  message: string;
}

interface WsPingMessage {
  type: "ping";
  timestamp: string;
}

interface WsPongMessage {
  type: "pong";
}

type WsIncomingMessage = 
  | WsWelcomeMessage 
  | WsEventMessage 
  | WsSubscribedMessage 
  | WsUnsubscribedMessage 
  | WsErrorMessage 
  | WsPingMessage 
  | WsPongMessage;

interface WsSubscribeMessage {
  type: "subscribe";
  channel: string;
}

interface WsUnsubscribeMessage {
  type: "unsubscribe";
  channel: string;
}

interface WsPingClientMessage {
  type: "ping";
}

type WsOutgoingMessage = WsSubscribeMessage | WsUnsubscribeMessage | WsPingClientMessage;

export interface UseRealtimeOptions {
  projectId: string;
  taskRunId?: string;
  autoConnect?: boolean;
  onEvent?: (event: RealtimeEvent) => void;
  onConnect?: () => void;
  onDisconnect?: (reason: string) => void;
  onError?: (error: Error) => void;
}

export function useRealtime(options: UseRealtimeOptions) {
  const {
    projectId,
    taskRunId,
    autoConnect = true,
    onEvent,
    onConnect,
    onDisconnect,
    onError,
  } = options;

  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimeoutRef = useRef<NodeJS.Timeout | null>(null);
  const pingIntervalRef = useRef<NodeJS.Timeout | null>(null);
  const [isConnected, setIsConnected] = useState(false);
  const [connectionError, setConnectionError] = useState<Error | null>(null);
  const reconnectAttemptsRef = useRef(0);
  const maxReconnectAttempts = 10;
  const reconnectDelay = 1000;

  const {
    setConnected,
    setConnecting,
    addEvent,
    setTaskRun,
    updateNodeStatus,
    updateAttemptStatus,
    addNotification,
  } = useRealtimeStore();

  const buildWsUrl = useCallback(() => {
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const host = process.env.NEXT_PUBLIC_WS_HOST || window.location.host;
    const token = getAccessToken();
    const tokenParam = token ? `?token=${encodeURIComponent(token)}` : "";
    return `${protocol}//${host}/api/v1/projects/${projectId}/ws${tokenParam}`;
  }, [projectId]);

  const connect = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) return;

    setConnecting(true);
    setConnectionError(null);

    const url = buildWsUrl();
    const ws = new WebSocket(url);

    ws.onopen = () => {
      setIsConnected(true);
      setConnected(true);
      setConnectionError(null);
      reconnectAttemptsRef.current = 0;
      onConnect?.();

      // Subscribe to project channel
      ws.send(JSON.stringify({ type: "subscribe", channel: `project:${projectId}` }));

      // Subscribe to task run channel if specified
      if (taskRunId) {
        ws.send(JSON.stringify({ type: "subscribe", channel: `task_run:${taskRunId}` }));
      }

      // Start ping interval
      pingIntervalRef.current = setInterval(() => {
        if (ws.readyState === WebSocket.OPEN) {
          ws.send(JSON.stringify({ type: "ping" }));
        }
      }, 30000);
    };

    ws.onclose = (event) => {
      setIsConnected(false);
      setConnected(false);
      
      if (pingIntervalRef.current) {
        clearInterval(pingIntervalRef.current);
        pingIntervalRef.current = null;
      }

      const reason = event.reason || `Code: ${event.code}`;
      onDisconnect?.(reason);

      // Attempt reconnection
      if (reconnectAttemptsRef.current < maxReconnectAttempts) {
        reconnectAttemptsRef.current++;
        const delay = reconnectDelay * Math.min(reconnectAttemptsRef.current, 5);
        reconnectTimeoutRef.current = setTimeout(connect, delay);
      }
    };

    ws.onerror = (event) => {
      const error = new Error("WebSocket connection error");
      setConnectionError(error);
      onError?.(error);
    };

    ws.onmessage = (event) => {
      try {
        const message: WsIncomingMessage = JSON.parse(event.data);

        switch (message.type) {
          case "welcome":
            // Handle welcome message with recent events
            if (message.recent_events) {
              message.recent_events.forEach((evt) => addEvent(evt));
            }
            break;

          case "event":
            addEvent(message.event);
            onEvent?.(message.event);

            // Handle specific event types
            switch (message.event.event_type) {
              case "task_run.started":
              case "task_run.completed":
              case "task_run.failed":
              case "task_run.cancelled":
              case "task_run.paused":
              case "task_run.resumed":
                if (message.event.payload.task_run) {
                  setTaskRun(message.event.payload.task_run as TaskRun);
                }
                break;

              case "node.started":
              case "node.completed":
              case "node.failed":
                if (message.event.node_id && message.event.payload.node) {
                  updateNodeStatus(
                    message.event.task_run_id!,
                    message.event.node_id,
                    message.event.payload.node as Partial<PlanNode>
                  );
                }
                break;

              case "attempt.started":
              case "attempt.completed":
              case "attempt.failed":
                if (message.event.attempt_id && message.event.payload.attempt) {
                  updateAttemptStatus(
                    message.event.task_run_id!,
                    message.event.attempt_id,
                    message.event.payload.attempt as Partial<Attempt>
                  );
                }
                break;

              case "approval.needed":
              case "approval.granted":
              case "approval.denied":
                // Approval events handled by approval store
                break;

              case "notification.created":
                if (message.event.payload.notification) {
                  addNotification(message.event.payload.notification as Notification);
                }
                break;
            }
            break;

          case "subscribed":
            // Subscription confirmed
            break;

          case "unsubscribed":
            // Unsubscription confirmed
            break;

          case "error":
            onError?.(new Error(message.message));
            break;

          case "ping":
            // Respond with pong
            ws.send(JSON.stringify({ type: "pong" }));
            break;

          case "pong":
            // Server responded to our ping
            break;
        }
      } catch (err) {
        console.error("Failed to parse WebSocket message:", err);
      }
    };

    wsRef.current = ws;
  }, [
    projectId,
    taskRunId,
    buildWsUrl,
    setConnected,
    setConnecting,
    addEvent,
    setTaskRun,
    updateNodeStatus,
    updateAttemptStatus,
    addNotification,
    onConnect,
    onDisconnect,
    onError,
  ]);

  const disconnect = useCallback(() => {
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current);
      reconnectTimeoutRef.current = null;
    }
    if (pingIntervalRef.current) {
      clearInterval(pingIntervalRef.current);
      pingIntervalRef.current = null;
    }
    if (wsRef.current) {
      wsRef.current.close(1000, "Client disconnect");
      wsRef.current = null;
    }
    setIsConnected(false);
    setConnected(false);
  }, [setConnected]);

  const send = useCallback((message: WsOutgoingMessage) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(message));
    }
  }, []);

  const subscribe = useCallback((channel: string) => {
    send({ type: "subscribe", channel });
  }, [send]);

  const unsubscribe = useCallback((channel: string) => {
    send({ type: "unsubscribe", channel });
  }, [send]);

  // Auto-connect on mount
  useEffect(() => {
    if (autoConnect) {
      connect();
    }
    return () => disconnect();
  }, [autoConnect, connect, disconnect]);

  // Reconnect when projectId or taskRunId changes
  useEffect(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      disconnect();
      // Small delay to ensure clean disconnect
      setTimeout(connect, 100);
    }
  }, [projectId, taskRunId, connect, disconnect]);

  return {
    isConnected,
    connectionError,
    connect,
    disconnect,
    send,
    subscribe,
    unsubscribe,
    ws: wsRef.current,
  };
}

export function useTaskRunRealtime(taskRunId: string, projectId: string) {
  return useRealtime({
    projectId,
    taskRunId,
    autoConnect: true,
  });
}

export function useProjectRealtime(projectId: string) {
  return useRealtime({
    projectId,
    autoConnect: true,
  });
}