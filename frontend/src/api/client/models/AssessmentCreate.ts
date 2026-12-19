/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
export type AssessmentCreate = {
    template_id: string;
    asset_id?: (string | null);
    name: string;
    description?: (string | null);
    scope?: Record<string, any>;
    plan_snapshot?: Record<string, any>;
    budget_usd?: (number | null);
    tags?: Array<string>;
};

