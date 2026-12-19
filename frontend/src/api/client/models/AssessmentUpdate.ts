/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { AssessmentStatus } from './AssessmentStatus';
export type AssessmentUpdate = {
    name?: (string | null);
    description?: (string | null);
    scope?: (Record<string, any> | null);
    plan_snapshot?: (Record<string, any> | null);
    budget_usd?: (number | null);
    tags?: (Array<string> | null);
    status?: (AssessmentStatus | null);
};

