/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
export type AuditLogRead = {
    id: string;
    project_id: (string | null);
    user_id: (string | null);
    action: string;
    resource_type: (string | null);
    resource_id: (string | null);
    details: Record<string, any>;
    ip_address: (string | null);
    user_agent: (string | null);
    created_at: string;
};

