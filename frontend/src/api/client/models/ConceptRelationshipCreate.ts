/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ConceptVersionCreatedBy } from './ConceptVersionCreatedBy';
import type { RelationshipConfidence } from './RelationshipConfidence';
import type { RelationshipType } from './RelationshipType';
export type ConceptRelationshipCreate = {
    to_concept_id: string;
    rel_type: RelationshipType;
    directed?: boolean;
    source_id?: (string | null);
    confidence?: RelationshipConfidence;
    created_by_kind: ConceptVersionCreatedBy;
};

