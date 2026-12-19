/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { EventType } from './EventType';
/**
 * Execution event response.
 */
export type ExecutionEventRead = {
    id: string;
    project_id: string;
    task_run_id: string;
    event_type: EventType;
    node_id: (string | null);
    attempt_id: (string | null);
    payload: Record<string, any>;
    sequence: number;
    created_at: string;
    updated_at: string;
};

