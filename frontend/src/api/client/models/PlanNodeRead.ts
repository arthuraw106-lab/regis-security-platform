/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { NodeStatus } from './NodeStatus';
/**
 * Plan node response.
 */
export type PlanNodeRead = {
    id: string;
    project_id: string;
    task_run_id: string;
    node_id: string;
    node_type: string;
    skill_name: (string | null);
    skill_version: (string | null);
    params: Record<string, any>;
    depends_on: Array<string>;
    max_retries: number;
    retry_delay_ms: number;
    timeout_ms: number;
    status: NodeStatus;
    output: (Record<string, any> | null);
    error: (string | null);
    started_at: (string | null);
    completed_at: (string | null);
    attempt_count: number;
    created_at: string;
    updated_at: string;
};

