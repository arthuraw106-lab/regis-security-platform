/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
/**
 * Event types for outbox and realtime.
 */
export enum EventType {
    TASK_CREATED = 'task.created',
    TASK_UPDATED = 'task.updated',
    TASK_DELETED = 'task.deleted',
    TASK_RUN_CREATED = 'task_run.created',
    TASK_RUN_STARTED = 'task_run.started',
    TASK_RUN_COMPLETED = 'task_run.completed',
    TASK_RUN_FAILED = 'task_run.failed',
    TASK_RUN_CANCELLED = 'task_run.cancelled',
    TASK_RUN_PAUSED = 'task_run.paused',
    TASK_RUN_RESUMED = 'task_run.resumed',
    NODE_STARTED = 'node.started',
    NODE_COMPLETED = 'node.completed',
    NODE_FAILED = 'node.failed',
    ATTEMPT_STARTED = 'attempt.started',
    ATTEMPT_COMPLETED = 'attempt.completed',
    ATTEMPT_FAILED = 'attempt.failed',
    APPROVAL_NEEDED = 'approval.needed',
    APPROVAL_GRANTED = 'approval.granted',
    APPROVAL_DENIED = 'approval.denied',
}
