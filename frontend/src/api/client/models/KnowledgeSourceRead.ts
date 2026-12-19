/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { KnowledgeSourceKind } from './KnowledgeSourceKind';
import type { KnowledgeSourceReliability } from './KnowledgeSourceReliability';
import type { KnowledgeSourceStatus } from './KnowledgeSourceStatus';
export type KnowledgeSourceRead = {
    kind: KnowledgeSourceKind;
    title: string;
    publisher?: (string | null);
    url?: (string | null);
    identifier?: (string | null);
    published_at?: (string | null);
    license?: (string | null);
    redistribution_allowed?: boolean;
    reliability?: KnowledgeSourceReliability;
    id: string;
    org_id: string;
    retrieved_at: string;
    last_verified_at: (string | null);
    content_sha256?: (string | null);
    snapshot_ref?: (string | null);
    status: KnowledgeSourceStatus;
    created_at: string;
    updated_at: string;
};

