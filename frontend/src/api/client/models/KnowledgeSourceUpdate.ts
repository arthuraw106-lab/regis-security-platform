/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { KnowledgeSourceReliability } from './KnowledgeSourceReliability';
import type { KnowledgeSourceStatus } from './KnowledgeSourceStatus';
export type KnowledgeSourceUpdate = {
    title?: (string | null);
    publisher?: (string | null);
    url?: (string | null);
    license?: (string | null);
    redistribution_allowed?: (boolean | null);
    reliability?: (KnowledgeSourceReliability | null);
    status?: (KnowledgeSourceStatus | null);
    last_verified_at?: (string | null);
};

