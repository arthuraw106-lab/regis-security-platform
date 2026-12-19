/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { AgentStatus } from './AgentStatus';
export type AgentRead = {
    name: string;
    description?: (string | null);
    id: string;
    project_id: string;
    current_version: (string | null);
    status: AgentStatus;
    role_template_id: (string | null);
};

