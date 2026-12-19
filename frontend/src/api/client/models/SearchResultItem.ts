/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ConceptKind } from './ConceptKind';
import type { ConceptStatus } from './ConceptStatus';
import type { ConceptVersionRead } from './ConceptVersionRead';
import type { KnowledgeScope } from './KnowledgeScope';
export type SearchResultItem = {
    concept_id: string;
    concept_slug: string;
    concept_kind: ConceptKind;
    category: (string | null);
    scope: KnowledgeScope;
    status: ConceptStatus;
    matched_terms: Array<string>;
    best_match_text: string;
    best_match_lang: string;
    keyword_score?: (number | null);
    semantic_score?: (number | null);
    combined_score: number;
    current_version?: (ConceptVersionRead | null);
    snippet?: (string | null);
};

