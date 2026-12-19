/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { TaskRunStatus } from './TaskRunStatus';
/**
 * Task run response.
 */
export type TaskRunRead = {
    input_params?: Record<string, any>;
    context?: Record<string, any>;
    budget_usd?: (number | null);
    idempotency_key?: (string | null);
    id: string;
    project_id: string;
    task_id: string;
    plan_snapshot: Record<string, any>;
    status: TaskRunStatus;
    error: (string | null);
    started_at: (string | null);
    completed_at: (string | null);
    budget_used_usd: number;
    triggered_by: (string | null);
    trigger_type: (string | null);
    created_at: string;
    updated_at: string;
};

