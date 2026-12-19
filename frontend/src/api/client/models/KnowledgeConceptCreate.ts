/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ConceptKind } from './ConceptKind';
import type { ConceptTermCreate } from './ConceptTermCreate';
import type { KnowledgeScope } from './KnowledgeScope';
export type KnowledgeConceptCreate = {
    scope?: KnowledgeScope;
    slug: string;
    category?: (string | null);
    concept_kind?: ConceptKind;
    external_ids?: Record<string, any>;
    canonical_key: string;
    initial_version?: (Record<string, any> | null);
    initial_terms?: (Array<ConceptTermCreate> | null);
};

