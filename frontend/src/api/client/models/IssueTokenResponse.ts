/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
/**
 * Response with issued token.
 */
export type IssueTokenResponse = {
    token: string;
    attempt_id: string;
    task_run_id: string;
    project_id: string;
    scope: string;
    expires_at: number;
};

