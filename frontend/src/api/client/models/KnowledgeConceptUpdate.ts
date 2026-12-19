/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ConceptKind } from './ConceptKind';
import type { ConceptStatus } from './ConceptStatus';
import type { KnowledgeScope } from './KnowledgeScope';
export type KnowledgeConceptUpdate = {
    scope?: (KnowledgeScope | null);
    slug?: (string | null);
    category?: (string | null);
    concept_kind?: (ConceptKind | null);
    external_ids?: (Record<string, any> | null);
    canonical_key?: (string | null);
    status?: (ConceptStatus | null);
    current_version_id?: (string | null);
};

