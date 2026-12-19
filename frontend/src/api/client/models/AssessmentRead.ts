/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { AssessmentKind } from './AssessmentKind';
import type { AssessmentStatus } from './AssessmentStatus';
export type AssessmentRead = {
    id: string;
    org_id: string;
    project_id: string;
    template_id: string;
    asset_id: (string | null);
    name: string;
    description: (string | null);
    kind: AssessmentKind;
    status: AssessmentStatus;
    scope: Record<string, any>;
    plan_snapshot: Record<string, any>;
    task_run_id: (string | null);
    budget_usd: (number | null);
    budget_used_usd: number;
    started_at: (string | null);
    completed_at: (string | null);
    scope_approved_by: (string | null);
    scope_approved_at: (string | null);
    plan_approved_by: (string | null);
    plan_approved_at: (string | null);
    tags: Array<string>;
    created_by: string;
    created_at: string;
    updated_at: string;
};

