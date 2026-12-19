/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { TaskStatus } from './TaskStatus';
/**
 * Task response.
 */
export type TaskRead = {
    name: string;
    description?: (string | null);
    plan?: Record<string, any>;
    default_params?: Record<string, any>;
    approval_policy?: (string | null);
    tags?: Array<string>;
    id: string;
    project_id: string;
    version: number;
    status: TaskStatus;
    created_at: string;
    updated_at: string;
};

