/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ConceptTermKind } from './ConceptTermKind';
import type { ConceptTermLang } from './ConceptTermLang';
export type ConceptTermRead = {
    lang: ConceptTermLang;
    text: string;
    kind?: ConceptTermKind;
    usage_note?: (string | null);
    source_id?: (string | null);
    id: string;
    concept_id: string;
    text_normalized: string;
};

