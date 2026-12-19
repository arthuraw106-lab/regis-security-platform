/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { KnowledgeSourceKind } from './KnowledgeSourceKind';
import type { KnowledgeSourceReliability } from './KnowledgeSourceReliability';
export type KnowledgeSourceCreate = {
    kind: KnowledgeSourceKind;
    title: string;
    publisher?: (string | null);
    url?: (string | null);
    identifier?: (string | null);
    published_at?: (string | null);
    license?: (string | null);
    redistribution_allowed?: boolean;
    reliability?: KnowledgeSourceReliability;
};

