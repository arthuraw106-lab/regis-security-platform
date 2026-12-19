/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
export type AgentRunCreate = {
    version_id?: (string | null);
    input_data?: Record<string, any>;
    /**
     * Runtime adapter to use (hermes, local)
     */
    runtime_adapter?: (string | null);
    /**
     * Budget limit in USD
     */
    budget_usd?: (number | null);
    /**
     * Trigger type: api, schedule, webhook, chat
     */
    trigger_type?: string;
};

