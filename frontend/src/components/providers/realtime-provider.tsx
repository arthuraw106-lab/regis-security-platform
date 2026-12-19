'use client';

import { createContext, useContext, useEffect, useState, useCallback, useRef, ReactNode } from 'react';

interface RealtimeEvent {
  type: string;
  projectId: string;
  runId?: string;
  nodeId?: string;
  seq: number;
  payload: unknown;
  timestamp: string;
}

interface RealtimeContextType {
  connect: (projectId: string, token: string) => void;
  disconnect: () => void;
  connected: boolean;
  reconnecting: boolean;
  lastSeq: number;
  subscribe: (projectId: string) => void;
  unsubscribe: (projectId: string) => void;
  onEvent: (callback: (event: RealtimeEvent) => void) => () => void;
}

const RealtimeContext = createContext<RealtimeContextType | undefined>(undefined);

const EVENT_CALLBACKS = new Set<(event: RealtimeEvent) => void>();

let ws: WebSocket | null = null;
let reconnectTimer: ReturnType<typeof setTimeout> | null = null;
let reconnecting = false;
let connected = false;
let lastSeq = 0;
const subscribedProjects = new Set<string>();
let currentProjectId: string | null = null;
let currentToken: string | null = null;

function notifyEvent(event: RealtimeEvent) {
  setLastSeq(event.seq);
  EVENT_CALLBACKS.forEach((cb) => cb(event));
}

function setLastSeq(seq: number) {
  if (seq > lastSeq) lastSeq = seq;
}

function connectWebSocket(projectId: string, token: string) {
  if (ws?.readyState === WebSocket.OPEN) return;
  
  currentProjectId = projectId;
  currentToken = token;
  reconnecting = false;
  
  const wsUrl = `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}/api/backend/projects/${projectId}/ws?token=${token}`;
  ws = new WebSocket(wsUrl);
  
  ws.onopen = () => {
    connected = true;
    reconnecting = false;
    // Subscribe to project channel
    ws?.send(JSON.stringify({ type: 'subscribe', channel: `project:${projectId}` }));
  };
  
  ws.onmessage = (event) => {
    try {
      const data = JSON.parse(event.data);
      handleMessage(data);
    } catch (e) {
      console.error('Failed to parse WebSocket message:', e);
    }
  };
  
  ws.onclose = (event) => {
    connected = false;
    if (!reconnecting && currentProjectId && currentToken) {
      reconnecting = true;
      reconnectTimer = setTimeout(() => {
        connectWebSocket(currentProjectId!, currentToken!);
      }, 2000);
    }
  };
  
  ws.onerror = (error) => {
    console.error('WebSocket error:', error);
  };
}

function handleMessage(data: Record<string, unknown>) {
  if (data.type === 'event' && data.event) {
    notifyEvent(data.event as RealtimeEvent);
  } else if (data.type === 'welcome' && Array.isArray(data.recent_events)) {
    // Handle welcome message with recent events
    data.recent_events.forEach((e: Record<string, unknown>) => notifyEvent(e as unknown as RealtimeEvent));
  }
}

export function RealtimeProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState({
    connected: false,
    reconnecting: false,
    lastSeq: 0,
  });

  // Sync external state to React state
  useEffect(() => {
    const interval = setInterval(() => {
      setState({
        connected,
        reconnecting,
        lastSeq,
      });
    }, 100);
    return () => clearInterval(interval);
  }, []);

  const connect = useCallback((projectId: string, token: string) => {
    connectWebSocket(projectId, token);
  }, []);

  const disconnect = useCallback(() => {
    if (ws) {
      ws.close();
      ws = null;
    }
    if (reconnectTimer) {
      clearTimeout(reconnectTimer);
      reconnectTimer = null;
    }
    currentProjectId = null;
    currentToken = null;
  }, []);

  const subscribe = useCallback((projectId: string) => {
    if (ws?.readyState === WebSocket.OPEN) {
      subscribedProjects.add(projectId);
      ws.send(JSON.stringify({ type: 'subscribe', channel: `project:${projectId}` }));
    }
  }, []);

  const unsubscribe = useCallback((projectId: string) => {
    if (ws?.readyState === WebSocket.OPEN) {
      subscribedProjects.delete(projectId);
      ws.send(JSON.stringify({ type: 'unsubscribe', channel: `project:${projectId}` }));
    }
  }, []);

  const onEvent = useCallback((callback: (event: RealtimeEvent) => void) => {
    EVENT_CALLBACKS.add(callback);
    return () => EVENT_CALLBACKS.delete(callback);
  }, []);

  return (
    <RealtimeContext.Provider
      value={{
        connect,
        disconnect,
        connected: state.connected,
        reconnecting: state.reconnecting,
        lastSeq: state.lastSeq,
        subscribe,
        unsubscribe,
        onEvent,
      }}
    >
      {children}
    </RealtimeContext.Provider>
  );
}

export function useRealtime() {
  const context = useContext(RealtimeContext);
  if (context === undefined) {
    throw new Error('useRealtime must be used within a RealtimeProvider');
  }
  return context;
}

export function useRealtimeEvent(callback: (event: RealtimeEvent) => void) {
  const { onEvent } = useRealtime();
  useEffect(() => onEvent(callback), [onEvent, callback]);
}