/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { FindingSeverity } from './FindingSeverity';
import type { FindingStatus } from './FindingStatus';
export type FindingRead = {
    id: string;
    org_id: string;
    project_id: string;
    assessment_id: string;
    task_run_id: (string | null);
    node_id: (string | null);
    attempt_id: (string | null);
    title: string;
    description: string;
    severity: FindingSeverity;
    status: FindingStatus;
    cwe_id: (string | null);
    capec_id: (string | null);
    cvss_vector: (string | null);
    cvss_score: (number | null);
    file_path: (string | null);
    line_start: (number | null);
    line_end: (number | null);
    function_name: (string | null);
    fingerprint: string;
    duplicate_of_id: (string | null);
    verified_by: (string | null);
    verified_at: (string | null);
    verification_note: (string | null);
    triaged_by: (string | null);
    triaged_at: (string | null);
    triage_note: (string | null);
    remediation_summary: (string | null);
    remediation_effort: (string | null);
    remediation_due: (string | null);
    confidence: number;
    tags: Array<string>;
    finding_metadata: Record<string, any>;
    created_at: string;
    updated_at: string;
};

