/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ReportFormat } from './ReportFormat';
import type { ReportStatus } from './ReportStatus';
export type ReportUpdate = {
    title?: (string | null);
    status?: (ReportStatus | null);
    format?: (ReportFormat | null);
    content_md?: (string | null);
    content_html?: (string | null);
    included_finding_ids?: (Array<string> | null);
    generation_metadata?: (Record<string, any> | null);
};

