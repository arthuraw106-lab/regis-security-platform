/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { EvidenceType } from './EvidenceType';
export type EvidenceCreate = {
    finding_id: string;
    type: EvidenceType;
    content?: (string | null);
    url?: (string | null);
    mime_type?: (string | null);
    size_bytes?: (number | null);
    description?: (string | null);
    sort_order?: number;
};

