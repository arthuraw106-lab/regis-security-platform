/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { AttemptStatus } from './AttemptStatus';
/**
 * Attempt response.
 */
export type AttemptRead = {
    id: string;
    project_id: string;
    task_run_id: string;
    node_id: string;
    attempt_number: number;
    status: AttemptStatus;
    input_params: Record<string, any>;
    output: (Record<string, any> | null);
    error: (string | null);
    started_at: (string | null);
    completed_at: (string | null);
    duration_ms: (number | null);
    executor: (string | null);
    mcp_token_id: (string | null);
    sandbox_id: (string | null);
    created_at: string;
    updated_at: string;
};

