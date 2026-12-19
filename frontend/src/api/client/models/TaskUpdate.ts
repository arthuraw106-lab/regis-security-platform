/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { TaskStatus } from './TaskStatus';
/**
 * Update task request.
 */
export type TaskUpdate = {
    description?: (string | null);
    plan?: (Record<string, any> | null);
    default_params?: (Record<string, any> | null);
    approval_policy?: (string | null);
    tags?: (Array<string> | null);
    status?: (TaskStatus | null);
};

