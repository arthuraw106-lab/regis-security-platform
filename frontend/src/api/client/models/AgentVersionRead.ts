/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { AgentVersionStatus } from './AgentVersionStatus';
export type AgentVersionRead = {
    version: string;
    config?: Record<string, any>;
    id: string;
    agent_id: string;
    status: AgentVersionStatus;
    validation_errors?: Array<Record<string, any>>;
    approved_at?: (string | null);
    approved_by?: (string | null);
    retired_at?: (string | null);
    retired_by?: (string | null);
};

