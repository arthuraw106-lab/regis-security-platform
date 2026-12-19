/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
/**
 * Usage summary response.
 */
export type UsageSummaryResponse = {
    project_id: string;
    period: Record<string, (string | null)>;
    summary: Record<string, number>;
    by_model: Array<Record<string, (number | string)>>;
    by_provider: Array<Record<string, (number | string)>>;
    by_status: Record<string, number>;
};

