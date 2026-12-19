/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { AgentRunStatus } from './AgentRunStatus';
export type AgentRunListItem = {
    id: string;
    agent_id: string;
    version_id: string;
    status: AgentRunStatus;
    started_at?: (string | null);
    completed_at?: (string | null);
    cost_usd?: (number | null);
    trigger_type?: (string | null);
};

