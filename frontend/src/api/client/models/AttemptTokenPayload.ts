/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
/**
 * Payload for attempt-scoped JWT tokens.
 */
export type AttemptTokenPayload = {
    sub: string;
    task_run_id: string;
    project_id: string;
    scope: string;
    iat: number;
    exp: number;
    jti: string;
};

