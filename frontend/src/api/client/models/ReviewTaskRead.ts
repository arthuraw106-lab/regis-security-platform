/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ConceptVersionCreatedBy } from './ConceptVersionCreatedBy';
import type { ReviewTaskKind } from './ReviewTaskKind';
import type { ReviewTaskState } from './ReviewTaskState';
export type ReviewTaskRead = {
    id: string;
    concept_version_id: (string | null);
    relationship_id: (string | null);
    kind: ReviewTaskKind;
    state: ReviewTaskState;
    assigned_to: (string | null);
    required_roles: Array<string>;
    opened_by_kind: ConceptVersionCreatedBy;
    due_at: (string | null);
    decision_note: (string | null);
    decided_by: (string | null);
    decided_at: (string | null);
    created_at: string;
    updated_at: string;
};

