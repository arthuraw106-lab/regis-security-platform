/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { AgentRunStatus } from './AgentRunStatus';
export type AgentRunRead = {
    id: string;
    agent_id: string;
    version_id: string;
    project_id: string;
    status: AgentRunStatus;
    input_data?: Record<string, any>;
    output_data?: (Record<string, any> | null);
    error?: (string | null);
    runtime_adapter?: (string | null);
    attempt_id?: (string | null);
    budget_usd?: (number | null);
    tokens_used?: (number | null);
    cost_usd?: (number | null);
    started_at?: (string | null);
    completed_at?: (string | null);
    triggered_by?: (string | null);
    trigger_type?: (string | null);
};

