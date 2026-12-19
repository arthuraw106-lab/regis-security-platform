/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { UsageByModel } from './UsageByModel';
import type { UsageByProvider } from './UsageByProvider';
export type UsageSummary = {
    project_id: string;
    period: Record<string, (string | null)>;
    summary: Record<string, any>;
    by_model: Array<UsageByModel>;
    by_provider: Array<UsageByProvider>;
};

