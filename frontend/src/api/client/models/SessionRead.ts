/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
export type SessionRead = {
    id: string;
    user_id: string;
    created_at: string;
    expires_at: string;
    last_seen_at: string;
    ip: (string | null);
    user_agent: (string | null);
    mfa_verified: boolean;
    current?: boolean;
};

