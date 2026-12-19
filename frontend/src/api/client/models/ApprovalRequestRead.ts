/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ApprovalStatus } from './ApprovalStatus';
export type ApprovalRequestRead = {
    title: string;
    description?: (string | null);
    action_hash: string;
    policy_ref?: (string | null);
    request_metadata?: Record<string, any>;
    scope_id?: (string | null);
    expires_at?: (string | null);
    id: string;
    project_id: string;
    requested_by: string;
    approved_by: (string | null);
    status: ApprovalStatus;
    decision_reason: (string | null);
    decided_at: (string | null);
    superseded_by: (string | null);
    consumed_at: (string | null);
    created_at: string;
    updated_at: string;
};

