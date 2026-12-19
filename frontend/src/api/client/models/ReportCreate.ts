/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ReportFormat } from './ReportFormat';
export type ReportCreate = {
    assessment_id: string;
    title: string;
    format?: ReportFormat;
    content_md?: (string | null);
    content_html?: (string | null);
    included_finding_ids?: Array<string>;
    generation_metadata?: Record<string, any>;
};

