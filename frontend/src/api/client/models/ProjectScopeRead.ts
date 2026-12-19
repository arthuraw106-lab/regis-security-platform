/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ScopeStatus } from './ScopeStatus';
export type ProjectScopeRead = {
    name: string;
    description?: (string | null);
    scope_definition?: Record<string, any>;
    expires_at?: (string | null);
    id: string;
    project_id: string;
    version: number;
    status: ScopeStatus;
    approved_at: (string | null);
    approved_by: (string | null);
    superseded_by: (string | null);
    created_at: string;
    updated_at: string;
};

