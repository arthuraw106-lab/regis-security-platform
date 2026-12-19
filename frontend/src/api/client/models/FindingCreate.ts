/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { FindingSeverity } from './FindingSeverity';
export type FindingCreate = {
    assessment_id: string;
    title: string;
    description: string;
    severity: FindingSeverity;
    cwe_id?: (string | null);
    capec_id?: (string | null);
    cvss_vector?: (string | null);
    cvss_score?: (number | null);
    file_path?: (string | null);
    line_start?: (number | null);
    line_end?: (number | null);
    function_name?: (string | null);
    fingerprint: string;
    confidence?: number;
    tags?: Array<string>;
    finding_metadata?: Record<string, any>;
    remediation_summary?: (string | null);
    remediation_effort?: (string | null);
    remediation_due?: (string | null);
};

