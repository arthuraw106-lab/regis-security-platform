/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ConceptKind } from './ConceptKind';
import type { ConceptOrigin } from './ConceptOrigin';
import type { ConceptStatus } from './ConceptStatus';
import type { ConceptTermRead } from './ConceptTermRead';
import type { ConceptVersionRead } from './ConceptVersionRead';
import type { KnowledgeScope } from './KnowledgeScope';
export type KnowledgeConceptDetail = {
    scope?: KnowledgeScope;
    slug: string;
    category?: (string | null);
    concept_kind?: ConceptKind;
    external_ids?: Record<string, any>;
    canonical_key: string;
    id: string;
    org_id: string;
    status: ConceptStatus;
    origin: ConceptOrigin;
    current_version_id: (string | null);
    created_at: string;
    updated_at: string;
    current_version?: (ConceptVersionRead | null);
    terms?: Array<ConceptTermRead>;
    tags?: Array<string>;
};

