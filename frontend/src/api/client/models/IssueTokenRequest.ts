/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
/**
 * Request to issue an attempt token.
 */
export type IssueTokenRequest = {
    /**
     * Attempt ID
     */
    attempt_id: string;
    /**
     * Task run ID
     */
    task_run_id: string;
    /**
     * Token scope
     */
    scope?: string;
    /**
     * Token TTL in seconds
     */
    ttl_seconds?: number;
};

