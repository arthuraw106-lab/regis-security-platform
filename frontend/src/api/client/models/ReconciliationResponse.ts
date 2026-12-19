/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
/**
 * Provider reconciliation response.
 */
export type ReconciliationResponse = {
    project_id: string;
    provider_id: string;
    period: Record<string, string>;
    local: Record<string, number>;
    provider: (Record<string, any> | null);
    discrepancy: (Record<string, any> | null);
};

