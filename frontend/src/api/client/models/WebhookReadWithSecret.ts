/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
/**
 * Webhook response including secret (for owner only).
 */
export type WebhookReadWithSecret = {
    id: string;
    name: string;
    url: string;
    events: (Array<string> | null);
    active: boolean;
    description: (string | null);
    last_delivery_at: (string | null);
    last_delivery_status: (number | null);
    failure_count: number;
    created_at: string;
    updated_at: string;
    secret?: (string | null);
};

