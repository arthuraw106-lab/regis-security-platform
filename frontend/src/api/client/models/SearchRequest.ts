/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ConceptKind } from './ConceptKind';
import type { KnowledgeScope } from './KnowledgeScope';
export type SearchRequest = {
    'q': string;
    org_id?: (string | null);
    project_id?: (string | null);
    kinds?: (Array<ConceptKind> | null);
    categories?: (Array<string> | null);
    scope?: (KnowledgeScope | null);
    include_semantic?: boolean;
    include_keyword?: boolean;
    limit?: number;
    offset?: number;
    min_score?: number;
};

