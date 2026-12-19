/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ConceptKind } from '../models/ConceptKind';
import type { ConceptStatus } from '../models/ConceptStatus';
import { ConceptTermLang } from '../models/ConceptTermLang';
import type { DictionarySuggestionResponse } from '../models/DictionarySuggestionResponse';
import type { KnowledgeConceptCreate } from '../models/KnowledgeConceptCreate';
import type { KnowledgeConceptDetail } from '../models/KnowledgeConceptDetail';
import type { KnowledgeConceptUpdate } from '../models/KnowledgeConceptUpdate';
import type { KnowledgeScope } from '../models/KnowledgeScope';
import type { KnowledgeSourceCreate } from '../models/KnowledgeSourceCreate';
import type { KnowledgeSourceRead } from '../models/KnowledgeSourceRead';
import type { KnowledgeSourceStatus } from '../models/KnowledgeSourceStatus';
import type { KnowledgeSourceUpdate } from '../models/KnowledgeSourceUpdate';
import type { PaginatedResponse_KnowledgeConceptRead_ } from '../models/PaginatedResponse_KnowledgeConceptRead_';
import type { PaginatedResponse_KnowledgeSourceRead_ } from '../models/PaginatedResponse_KnowledgeSourceRead_';
import type { PaginatedResponse_ReviewTaskRead_ } from '../models/PaginatedResponse_ReviewTaskRead_';
import type { ReviewTaskKind } from '../models/ReviewTaskKind';
import type { ReviewTaskState } from '../models/ReviewTaskState';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class DictionaryService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * Create Knowledge Source
     * Create a new knowledge source.
     * @param orgId Organization ID
     * @param requestBody
     * @returns KnowledgeSourceRead Successful Response
     * @throws ApiError
     */
    public createKnowledgeSourceApiV1DictionarySourcesPost(
        orgId: string,
        requestBody: KnowledgeSourceCreate,
    ): CancelablePromise<KnowledgeSourceRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/dictionary/sources',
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
     * List Knowledge Sources
     * List knowledge sources.
     * @param orgId Organization ID
     * @param kind
     * @param status
     * @param page
     * @param pageSize
     * @returns PaginatedResponse_KnowledgeSourceRead_ Successful Response
     * @throws ApiError
     */
    public listKnowledgeSourcesApiV1DictionarySourcesGet(
        orgId: string,
        kind?: (string | null),
        status?: (KnowledgeSourceStatus | null),
        page: number = 1,
        pageSize: number = 20,
    ): CancelablePromise<PaginatedResponse_KnowledgeSourceRead_> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/dictionary/sources',
            query: {
                'org_id': orgId,
                'kind': kind,
                'status': status,
                'page': page,
                'page_size': pageSize,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get Knowledge Source
     * Get a knowledge source by ID.
     * @param sourceId
     * @param orgId Organization ID
     * @returns KnowledgeSourceRead Successful Response
     * @throws ApiError
     */
    public getKnowledgeSourceApiV1DictionarySourcesSourceIdGet(
        sourceId: string,
        orgId: string,
    ): CancelablePromise<KnowledgeSourceRead> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/dictionary/sources/{source_id}',
            path: {
                'source_id': sourceId,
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
     * Update Knowledge Source
     * Update a knowledge source.
     * @param sourceId
     * @param orgId Organization ID
     * @param requestBody
     * @returns KnowledgeSourceRead Successful Response
     * @throws ApiError
     */
    public updateKnowledgeSourceApiV1DictionarySourcesSourceIdPatch(
        sourceId: string,
        orgId: string,
        requestBody: KnowledgeSourceUpdate,
    ): CancelablePromise<KnowledgeSourceRead> {
        return this.httpRequest.request({
            method: 'PATCH',
            url: '/api/v1/dictionary/sources/{source_id}',
            path: {
                'source_id': sourceId,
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
     * Create Concept
     * Create a new dictionary concept.
     * @param orgId Organization ID
     * @param requestBody
     * @returns KnowledgeConceptDetail Successful Response
     * @throws ApiError
     */
    public createConceptApiV1DictionaryConceptsPost(
        orgId: string,
        requestBody: KnowledgeConceptCreate,
    ): CancelablePromise<KnowledgeConceptDetail> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/dictionary/concepts',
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
     * List Concepts
     * List dictionary concepts with filtering.
     * @param orgId Organization ID
     * @param scope
     * @param status
     * @param kind
     * @param category
     * @param q Search term
     * @param page
     * @param pageSize
     * @returns PaginatedResponse_KnowledgeConceptRead_ Successful Response
     * @throws ApiError
     */
    public listConceptsApiV1DictionaryConceptsGet(
        orgId: string,
        scope?: (KnowledgeScope | null),
        status?: (ConceptStatus | null),
        kind?: (ConceptKind | null),
        category?: (string | null),
        q?: (string | null),
        page: number = 1,
        pageSize: number = 20,
    ): CancelablePromise<PaginatedResponse_KnowledgeConceptRead_> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/dictionary/concepts',
            query: {
                'org_id': orgId,
                'scope': scope,
                'status': status,
                'kind': kind,
                'category': category,
                'q': q,
                'page': page,
                'page_size': pageSize,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get Concept
     * Get a concept with full details.
     * @param conceptId
     * @param orgId Organization ID
     * @returns KnowledgeConceptDetail Successful Response
     * @throws ApiError
     */
    public getConceptApiV1DictionaryConceptsConceptIdGet(
        conceptId: string,
        orgId: string,
    ): CancelablePromise<KnowledgeConceptDetail> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/dictionary/concepts/{concept_id}',
            path: {
                'concept_id': conceptId,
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
     * Update Concept
     * Update a concept (creates new version if content changes).
     * @param conceptId
     * @param orgId Organization ID
     * @param requestBody
     * @returns KnowledgeConceptDetail Successful Response
     * @throws ApiError
     */
    public updateConceptApiV1DictionaryConceptsConceptIdPatch(
        conceptId: string,
        orgId: string,
        requestBody: KnowledgeConceptUpdate,
    ): CancelablePromise<KnowledgeConceptDetail> {
        return this.httpRequest.request({
            method: 'PATCH',
            url: '/api/v1/dictionary/concepts/{concept_id}',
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
     * Delete Concept
     * Delete a concept (soft delete via status).
     * @param conceptId
     * @param orgId Organization ID
     * @returns void
     * @throws ApiError
     */
    public deleteConceptApiV1DictionaryConceptsConceptIdDelete(
        conceptId: string,
        orgId: string,
    ): CancelablePromise<void> {
        return this.httpRequest.request({
            method: 'DELETE',
            url: '/api/v1/dictionary/concepts/{concept_id}',
            path: {
                'concept_id': conceptId,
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
     * Get Dictionary Suggestions
     * Get term suggestions for autocomplete.
     * @param orgId Organization ID
     * @param prefix
     * @param lang
     * @param limit
     * @param kinds
     * @param categories
     * @returns DictionarySuggestionResponse Successful Response
     * @throws ApiError
     */
    public getDictionarySuggestionsApiV1DictionarySuggestionsGet(
        orgId: string,
        prefix: string,
        lang: ConceptTermLang = ConceptTermLang.EN,
        limit: number = 10,
        kinds?: (Array<ConceptKind> | null),
        categories?: (Array<string> | null),
    ): CancelablePromise<DictionarySuggestionResponse> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/dictionary/suggestions',
            query: {
                'org_id': orgId,
                'prefix': prefix,
                'lang': lang,
                'limit': limit,
                'kinds': kinds,
                'categories': categories,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * List Review Tasks
     * List review tasks.
     * @param orgId Organization ID
     * @param state
     * @param kind
     * @param assignedToMe
     * @param page
     * @param pageSize
     * @returns PaginatedResponse_ReviewTaskRead_ Successful Response
     * @throws ApiError
     */
    public listReviewTasksApiV1DictionaryReviewGet(
        orgId: string,
        state?: (ReviewTaskState | null),
        kind?: (ReviewTaskKind | null),
        assignedToMe: boolean = false,
        page: number = 1,
        pageSize: number = 20,
    ): CancelablePromise<PaginatedResponse_ReviewTaskRead_> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/dictionary/review',
            query: {
                'org_id': orgId,
                'state': state,
                'kind': kind,
                'assigned_to_me': assignedToMe,
                'page': page,
                'page_size': pageSize,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
}
