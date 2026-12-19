/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ConceptKind } from './ConceptKind';
import type { ConceptTermKind } from './ConceptTermKind';
import type { ConceptTermLang } from './ConceptTermLang';
import type { KnowledgeScope } from './KnowledgeScope';
export type DictionarySuggestionItem = {
    concept_id: string;
    concept_slug: string;
    concept_kind: ConceptKind;
    term_text: string;
    term_lang: ConceptTermLang;
    term_kind: ConceptTermKind;
    category: (string | null);
    scope: KnowledgeScope;
};

