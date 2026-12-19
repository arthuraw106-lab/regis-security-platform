/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { EvidenceType } from './EvidenceType';
export type EvidenceRead = {
    id: string;
    org_id: string;
    finding_id: string;
    type: EvidenceType;
    content: (string | null);
    content_hash: (string | null);
    redacted_content: (string | null);
    is_redacted: boolean;
    redaction_note: (string | null);
    url: (string | null);
    mime_type: (string | null);
    size_bytes: (number | null);
    description: (string | null);
    sort_order: number;
    uploaded_by: string;
    created_at: string;
    updated_at: string;
};

