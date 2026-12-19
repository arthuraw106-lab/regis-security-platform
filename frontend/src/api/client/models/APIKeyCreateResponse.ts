/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
/**
 * Response for API key creation - includes the raw key (only shown once).
 */
export type APIKeyCreateResponse = {
    name: string;
    scopes?: Record<string, any>;
    expires_at?: (string | null);
    id: string;
    project_id: string;
    user_id: string;
    prefix: string;
    last_used_at: (string | null);
    is_active: boolean;
    created_at: string;
    updated_at: string;
    key: string;
};

