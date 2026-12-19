/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
/**
 * Request to create a webhook.
 */
export type WebhookCreate = {
    /**
     * Webhook name
     */
    name: string;
    /**
     * Webhook endpoint URL
     */
    url: string;
    /**
     * HMAC secret for signature verification
     */
    secret?: (string | null);
    /**
     * Event types to subscribe to (['*'] for all)
     */
    events?: (Array<string> | null);
    /**
     * Optional description
     */
    description?: (string | null);
};

