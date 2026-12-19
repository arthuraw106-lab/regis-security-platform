/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
/**
 * Create task request.
 */
export type TaskCreate = {
    name: string;
    description?: (string | null);
    plan?: Record<string, any>;
    default_params?: Record<string, any>;
    approval_policy?: (string | null);
    tags?: Array<string>;
};

