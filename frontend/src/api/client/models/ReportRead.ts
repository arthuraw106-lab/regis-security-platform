/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ReportFormat } from './ReportFormat';
import type { ReportStatus } from './ReportStatus';
export type ReportRead = {
    id: string;
    org_id: string;
    project_id: string;
    assessment_id: string;
    title: string;
    version: number;
    status: ReportStatus;
    format: ReportFormat;
    content_md: (string | null);
    content_html: (string | null);
    blob_ref: (string | null);
    included_finding_ids: Array<string>;
    findings_by_severity: Record<string, number>;
    findings_by_status: Record<string, number>;
    reviewed_by: (string | null);
    reviewed_at: (string | null);
    approved_by: (string | null);
    approved_at: (string | null);
    released_by: (string | null);
    released_at: (string | null);
    generated_by: string;
    generation_metadata: Record<string, any>;
    created_at: string;
    updated_at: string;
};

