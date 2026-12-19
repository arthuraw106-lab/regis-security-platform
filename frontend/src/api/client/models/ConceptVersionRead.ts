/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ConceptVersionCreatedBy } from './ConceptVersionCreatedBy';
import type { ConceptVersionStatus } from './ConceptVersionStatus';
export type ConceptVersionRead = {
    original_definition?: (string | null);
    original_definition_source_id?: (string | null);
    explanation_en?: (string | null);
    explanation_fa?: (string | null);
    technical_explanation?: (string | null);
    practical_context?: (string | null);
    examples?: Record<string, any>;
    change_summary?: (string | null);
    created_by_kind: ConceptVersionCreatedBy;
    status?: ConceptVersionStatus;
    id: string;
    concept_id: string;
    version_no: number;
    approved_at: (string | null);
    content_hash?: (string | null);
    created_by_id?: (string | null);
    created_at: string;
    updated_at: string;
};

