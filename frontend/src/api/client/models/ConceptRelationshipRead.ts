/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ConceptVersionCreatedBy } from './ConceptVersionCreatedBy';
import type { RelationshipConfidence } from './RelationshipConfidence';
import type { RelationshipStatus } from './RelationshipStatus';
import type { RelationshipType } from './RelationshipType';
export type ConceptRelationshipRead = {
    to_concept_id: string;
    rel_type: RelationshipType;
    directed?: boolean;
    source_id?: (string | null);
    confidence?: RelationshipConfidence;
    created_by_kind: ConceptVersionCreatedBy;
    id: string;
    from_concept_id: string;
    status: RelationshipStatus;
    reviewed_by?: (string | null);
    created_at: string;
    updated_at: string;
};

