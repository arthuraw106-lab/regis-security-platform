/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { FindingSeverity } from './FindingSeverity';
import type { FindingStatus } from './FindingStatus';
export type FindingUpdate = {
    title?: (string | null);
    description?: (string | null);
    severity?: (FindingSeverity | null);
    status?: (FindingStatus | null);
    cwe_id?: (string | null);
    capec_id?: (string | null);
    cvss_vector?: (string | null);
    cvss_score?: (number | null);
    file_path?: (string | null);
    line_start?: (number | null);
    line_end?: (number | null);
    function_name?: (string | null);
    confidence?: (number | null);
    tags?: (Array<string> | null);
    finding_metadata?: (Record<string, any> | null);
    remediation_summary?: (string | null);
    remediation_effort?: (string | null);
    remediation_due?: (string | null);
    verification_note?: (string | null);
    triage_note?: (string | null);
};

