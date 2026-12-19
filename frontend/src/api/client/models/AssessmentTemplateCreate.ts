/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { AssessmentKind } from './AssessmentKind';
export type AssessmentTemplateCreate = {
    name: string;
    description?: (string | null);
    kind: AssessmentKind;
    template_spec?: Record<string, any>;
    required_approvers?: Array<string>;
    default_budget_usd?: (number | null);
    default_timeout_ms?: number;
};

