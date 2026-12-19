/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ConceptRelationshipCreate } from '../models/ConceptRelationshipCreate';
import type { ConceptRelationshipRead } from '../models/ConceptRelationshipRead';
import type { PaginatedResponse_ConceptRelationshipRead_ } from '../models/PaginatedResponse_ConceptRelationshipRead_';
import { RelationshipConfidence } from '../models/RelationshipConfidence';
import { RelationshipStatus } from '../models/RelationshipStatus';
import type { RelationshipType } from '../models/RelationshipType';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class KnowledgeGraphService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * Create Relationship
     * Create a relationship from this concept to another.
     * @param conceptId
     * @param orgId Organization ID
     * @param requestBody
     * @returns ConceptRelationshipRead Successful Response
     * @throws ApiError
     */
    public createRelationshipApiV1KnowledgeConceptsConceptIdRelationshipsPost(
        conceptId: string,
        orgId: string,
        requestBody: ConceptRelationshipCreate,
    ): CancelablePromise<ConceptRelationshipRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/knowledge/concepts/{concept_id}/relationships',
            path: {
                'concept_id': conceptId,
            },
            query: {
                'org_id': orgId,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * List Relationships
     * List relationships for a concept.
     * @param conceptId
     * @param orgId Organization ID
     * @param direction
     * @param relType
     * @param status
     * @param confidence
     * @param page
     * @param pageSize
     * @returns PaginatedResponse_ConceptRelationshipRead_ Successful Response
     * @throws ApiError
     */
    public listRelationshipsApiV1KnowledgeConceptsConceptIdRelationshipsGet(
        conceptId: string,
        orgId: string,
        direction: string = 'outgoing',
        relType?: (RelationshipType | null),
        status?: (RelationshipStatus | null),
        confidence?: (RelationshipConfidence | null),
        page: number = 1,
        pageSize: number = 50,
    ): CancelablePromise<PaginatedResponse_ConceptRelationshipRead_> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/knowledge/concepts/{concept_id}/relationships',
            path: {
                'concept_id': conceptId,
            },
            query: {
                'org_id': orgId,
                'direction': direction,
                'rel_type': relType,
                'status': status,
                'confidence': confidence,
                'page': page,
                'page_size': pageSize,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Update Relationship
     * Update relationship status/confidence (review action).
     * @param relationshipId
     * @param orgId Organization ID
     * @param status
     * @param confidence
     * @param reviewed
     * @returns ConceptRelationshipRead Successful Response
     * @throws ApiError
     */
    public updateRelationshipApiV1KnowledgeRelationshipsRelationshipIdPatch(
        relationshipId: string,
        orgId: string,
        status?: (RelationshipStatus | null),
        confidence?: (RelationshipConfidence | null),
        reviewed: boolean = false,
    ): CancelablePromise<ConceptRelationshipRead> {
        return this.httpRequest.request({
            method: 'PATCH',
            url: '/api/v1/knowledge/relationships/{relationship_id}',
            path: {
                'relationship_id': relationshipId,
            },
            query: {
                'org_id': orgId,
                'status': status,
                'confidence': confidence,
                'reviewed': reviewed,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Delete Relationship
     * Delete a relationship.
     * @param relationshipId
     * @param orgId Organization ID
     * @returns void
     * @throws ApiError
     */
    public deleteRelationshipApiV1KnowledgeRelationshipsRelationshipIdDelete(
        relationshipId: string,
        orgId: string,
    ): CancelablePromise<void> {
        return this.httpRequest.request({
            method: 'DELETE',
            url: '/api/v1/knowledge/relationships/{relationship_id}',
            path: {
                'relationship_id': relationshipId,
            },
            query: {
                'org_id': orgId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get Neighbors
     * Get neighbor concepts up to N hops (breadth-first).
     * @param conceptId
     * @param orgId Organization ID
     * @param depth
     * @param relTypes
     * @param direction
     * @param minConfidence
     * @param statusFilter
     * @param limit
     * @returns any Successful Response
     * @throws ApiError
     */
    public getNeighborsApiV1KnowledgeGraphNeighborsGet(
        conceptId: string,
        orgId: string,
        depth: number = 1,
        relTypes?: (Array<RelationshipType> | null),
        direction: string = 'both',
        minConfidence: RelationshipConfidence = RelationshipConfidence.SUGGESTED,
        statusFilter: RelationshipStatus = RelationshipStatus.APPROVED,
        limit: number = 100,
    ): CancelablePromise<Record<string, any>> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/knowledge/graph/neighbors',
            query: {
                'concept_id': conceptId,
                'org_id': orgId,
                'depth': depth,
                'rel_types': relTypes,
                'direction': direction,
                'min_confidence': minConfidence,
                'status_filter': statusFilter,
                'limit': limit,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Find Path
     * Find shortest path between two concepts (BFS).
     * @param fromConceptId
     * @param toConceptId
     * @param orgId Organization ID
     * @param maxDepth
     * @param relTypes
     * @param statusFilter
     * @returns any Successful Response
     * @throws ApiError
     */
    public findPathApiV1KnowledgeGraphPathGet(
        fromConceptId: string,
        toConceptId: string,
        orgId: string,
        maxDepth: number = 4,
        relTypes?: (Array<RelationshipType> | null),
        statusFilter: RelationshipStatus = RelationshipStatus.APPROVED,
    ): CancelablePromise<Record<string, any>> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/knowledge/graph/path',
            query: {
                'from_concept_id': fromConceptId,
                'to_concept_id': toConceptId,
                'org_id': orgId,
                'max_depth': maxDepth,
                'rel_types': relTypes,
                'status_filter': statusFilter,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Find Duplicates
     * Find potential duplicate concepts using trigram similarity on terms.
     * @param orgId Organization ID
     * @param conceptId
     * @param threshold
     * @param limit
     * @returns any Successful Response
     * @throws ApiError
     */
    public findDuplicatesApiV1KnowledgeDuplicatesGet(
        orgId: string,
        conceptId?: (string | null),
        threshold: number = 0.85,
        limit: number = 50,
    ): CancelablePromise<Record<string, any>> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/knowledge/duplicates',
            query: {
                'org_id': orgId,
                'concept_id': conceptId,
                'threshold': threshold,
                'limit': limit,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Propose Merge
     * Propose merging two concepts (creates review task).
     * @param conceptId
     * @param targetId
     * @param orgId Organization ID
     * @param reason
     * @returns any Successful Response
     * @throws ApiError
     */
    public proposeMergeApiV1KnowledgeConceptsConceptIdMergeTargetIdPost(
        conceptId: string,
        targetId: string,
        orgId: string,
        reason: string,
    ): CancelablePromise<Record<string, any>> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/knowledge/concepts/{concept_id}/merge/{target_id}',
            path: {
                'concept_id': conceptId,
                'target_id': targetId,
            },
            query: {
                'org_id': orgId,
                'reason': reason,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
}
