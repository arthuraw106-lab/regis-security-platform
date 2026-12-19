/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { AssessmentKind } from './AssessmentKind';
export type AssessmentTemplateRead = {
    id: string;
    org_id: string;
    name: string;
    description: (string | null);
    kind: AssessmentKind;
    template_spec: Record<string, any>;
    required_approvers: Array<string>;
    default_budget_usd: (number | null);
    default_timeout_ms: number;
    version: number;
    is_active: boolean;
    created_by: string;
    created_at: string;
    updated_at: string;
};

