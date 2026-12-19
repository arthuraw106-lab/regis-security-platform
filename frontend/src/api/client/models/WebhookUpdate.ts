/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
/**
 * Request to update a webhook.
 */
export type WebhookUpdate = {
    name?: (string | null);
    url?: (string | null);
    secret?: (string | null);
    events?: (Array<string> | null);
    description?: (string | null);
    active?: (boolean | null);
};

