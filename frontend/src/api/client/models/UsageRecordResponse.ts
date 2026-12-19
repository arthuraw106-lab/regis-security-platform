/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
/**
 * Usage record response.
 */
export type UsageRecordResponse = {
    id: string;
    project_id: string;
    task_run_id?: (string | null);
    attempt_id?: (string | null);
    provider_id: string;
    model_id: string;
    request_type: string;
    prompt_tokens: number;
    completion_tokens: number;
    total_tokens: number;
    prompt_cost_usd: number;
    completion_cost_usd: number;
    total_cost_usd: number;
    input_price_per_1m_usd: number;
    output_price_per_1m_usd: number;
    latency_ms: number;
    status: string;
    error_message?: (string | null);
    refusal_reason?: (string | null);
    refusal_details?: (Record<string, any> | null);
    request_metadata: Record<string, any>;
    response_metadata: Record<string, any>;
    idempotency_key?: (string | null);
    occurred_at: string;
    created_at: string;
};

