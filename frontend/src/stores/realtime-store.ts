"use client";

import { create } from "zustand";
import { subscribeWithSelector } from "zustand/middleware";
import type { RealtimeEvent } from "@/hooks/use-realtime";

export interface TaskRun {
  id: string;
  project_id: string;
  task_id: string;
  status: string;
  input: Record<string, unknown>;
  output: Record<string, unknown> | null;
  error: string | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface PlanNode {
  id: string;
  task_run_id: string;
  node_id: string;
  name: string;
  node_type: string;
  skill_name: string | null;
  params: Record<string, unknown>;
  depends_on: string[];
  status: string;
  output: Record<string, unknown> | null;
  error: string | null;
  started_at: string | null;
  completed_at: string | null;
}

export interface Attempt {
  id: string;
  task_run_id: string;
  node_id: string;
  attempt_number: number;
  status: string;
  input_params: Record<string, unknown>;
  output: Record<string, unknown> | null;
  error: string | null;
  started_at: string | null;
  completed_at: string | null;
  duration_ms: number | null;
  executor: string | null;
}

export interface Notification {
  id: string;
  project_id: string;
  user_id: string;
  type: string;
  title: string;
  message: string;
  data: Record<string, unknown>;
  read: boolean;
  created_at: string;
}

interface RealtimeState {
  // Connection state
  isConnected: boolean;
  isConnecting: boolean;
  connectionError: string | null;

  // Events
  events: RealtimeEvent[];
  maxEvents: number;

  // Task run state
  currentTaskRun: TaskRun | null;
  taskRuns: Map<string, TaskRun>;

  // Node state
  nodes: Map<string, PlanNode>;

  // Attempt state
  attempts: Map<string, Attempt>;

  // Notifications
  notifications: Notification[];
  unreadCount: number;

  // Actions
  setConnected: (connected: boolean) => void;
  setConnecting: (connecting: boolean) => void;
  setConnectionError: (error: string | null) => void;

  addEvent: (event: RealtimeEvent) => void;
  clearEvents: () => void;

  setTaskRun: (taskRun: TaskRun) => void;
  removeTaskRun: (taskRunId: string) => void;

  setNode: (node: PlanNode) => void;
  updateNodeStatus: (taskRunId: string, nodeId: string, node: Partial<PlanNode>) => void;
  removeNode: (nodeId: string) => void;

  setAttempt: (attempt: Attempt) => void;
  updateAttemptStatus: (taskRunId: string, attemptId: string, attempt: Partial<Attempt>) => void;

  addNotification: (notification: Notification) => void;
  markNotificationRead: (notificationId: string) => void;
  markAllNotificationsRead: () => void;
  removeNotification: (notificationId: string) => void;
}

export const useRealtimeStore = create<RealtimeState>()(
  subscribeWithSelector((set, get) => ({
    // Connection state
    isConnected: false,
    isConnecting: false,
    connectionError: null,

    // Events
    events: [],
    maxEvents: 1000,

    // Task run state
    currentTaskRun: null,
    taskRuns: new Map(),

    // Node state
    nodes: new Map(),

    // Attempt state
    attempts: new Map(),

    // Notifications
    notifications: [],
    unreadCount: 0,

    // Actions
    setConnected: (connected) => set({ isConnected: connected }),
    setConnecting: (connecting) => set({ isConnecting: connecting }),
    setConnectionError: (error) => set({ connectionError: error }),

    addEvent: (event) =>
      set((state) => {
        const newEvents = [...state.events, event];
        if (newEvents.length > state.maxEvents) {
          newEvents.splice(0, newEvents.length - state.maxEvents);
        }
        return { events: newEvents };
      }),

    clearEvents: () => set({ events: [] }),

    setTaskRun: (taskRun) =>
      set((state) => {
        const newTaskRuns = new Map(state.taskRuns);
        newTaskRuns.set(taskRun.id, taskRun);
        return {
          currentTaskRun: taskRun,
          taskRuns: newTaskRuns,
        };
      }),

    removeTaskRun: (taskRunId) =>
      set((state) => {
        const newTaskRuns = new Map(state.taskRuns);
        newTaskRuns.delete(taskRunId);
        const current = state.currentTaskRun?.id === taskRunId ? null : state.currentTaskRun;
        return { currentTaskRun: current, taskRuns: newTaskRuns };
      }),

    setNode: (node) =>
      set((state) => {
        const newNodes = new Map(state.nodes);
        newNodes.set(node.node_id, node);
        return { nodes: newNodes };
      }),

    updateNodeStatus: (taskRunId, nodeId, updates) =>
      set((state) => {
        const node = state.nodes.get(nodeId);
        if (!node) return state;
        const newNodes = new Map(state.nodes);
        newNodes.set(nodeId, { ...node, ...updates });
        return { nodes: newNodes };
      }),

    removeNode: (nodeId) =>
      set((state) => {
        const newNodes = new Map(state.nodes);
        newNodes.delete(nodeId);
        return { nodes: newNodes };
      }),

    setAttempt: (attempt) =>
      set((state) => {
        const newAttempts = new Map(state.attempts);
        newAttempts.set(attempt.id, attempt);
        return { attempts: newAttempts };
      }),

    updateAttemptStatus: (taskRunId, attemptId, updates) =>
      set((state) => {
        const attempt = state.attempts.get(attemptId);
        if (!attempt) return state;
        const newAttempts = new Map(state.attempts);
        newAttempts.set(attemptId, { ...attempt, ...updates });
        return { attempts: newAttempts };
      }),

    addNotification: (notification) =>
      set((state) => {
        const exists = state.notifications.some((n) => n.id === notification.id);
        if (exists) return state;
        return {
          notifications: [notification, ...state.notifications],
          unreadCount: state.unreadCount + (notification.read ? 0 : 1),
        };
      }),

    markNotificationRead: (notificationId) =>
      set((state) => {
        const notification = state.notifications.find((n) => n.id === notificationId);
        if (!notification || notification.read) return state;
        return {
          notifications: state.notifications.map((n) =>
            n.id === notificationId ? { ...n, read: true } : n
          ),
          unreadCount: Math.max(0, state.unreadCount - 1),
        };
      }),

    markAllNotificationsRead: () =>
      set((state) => ({
        notifications: state.notifications.map((n) => ({ ...n, read: true })),
        unreadCount: 0,
      })),

    removeNotification: (notificationId) =>
      set((state) => {
        const notification = state.notifications.find((n) => n.id === notificationId);
        return {
          notifications: state.notifications.filter((n) => n.id !== notificationId),
          unreadCount: state.unreadCount - (notification && !notification.read ? 1 : 0),
        };
      }),
  }))
);

// Selectors for common use cases
export const selectTaskRun = (taskRunId: string) => (state: RealtimeState) =>
  state.taskRuns.get(taskRunId) || null;

export const selectNodesForTaskRun = (taskRunId: string) => (state: RealtimeState) =>
  Array.from(state.nodes.values()).filter((n) => n.task_run_id === taskRunId);

export const selectAttemptsForNode = (nodeId: string) => (state: RealtimeState) =>
  Array.from(state.attempts.values()).filter((a) => a.node_id === nodeId);

export const selectUnreadNotifications = (state: RealtimeState) =>
  state.notifications.filter((n) => !n.read);

export const selectRecentEvents = (limit: number = 50) => (state: RealtimeState) =>
  state.events.slice(-limit);