/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { Body_search_suggestions_api_v1_search_suggestions_get } from '../models/Body_search_suggestions_api_v1_search_suggestions_get';
import type { CitationValidationResult } from '../models/CitationValidationResult';
import { ConceptTermLang } from '../models/ConceptTermLang';
import type { DictionarySuggestionResponse } from '../models/DictionarySuggestionResponse';
import type { SearchRequest } from '../models/SearchRequest';
import type { SearchResponse } from '../models/SearchResponse';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class SearchService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * Hybrid Search
     * Hybrid search: keyword (trigram/FTS) + semantic (pgvector) with reciprocal rank fusion.
     *
     * - **q**: Search query text
     * - **org_id**: Organization to search within
     * - **project_id**: Optional project filter
     * - **kinds**: Filter by concept kinds
     * - **categories**: Filter by categories
     * - **scope**: Filter by scope (global/org/project)
     * - **include_semantic**: Enable semantic search component
     * - **include_keyword**: Enable keyword search component
     * - **limit**: Results per page (max 100)
     * - **offset**: Pagination offset
     * - **min_score**: Minimum combined score threshold
     * @param requestBody
     * @returns SearchResponse Successful Response
     * @throws ApiError
     */
    public hybridSearchApiV1SearchPost(
        requestBody: SearchRequest,
    ): CancelablePromise<SearchResponse> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/search',
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Search Suggestions
     * Prefix autocomplete for dictionary terms.
     *
     * - **prefix**: Text prefix to complete
     * - **lang**: Language filter (default: en)
     * - **limit**: Max suggestions (default: 10, max: 50)
     * - **kinds**: Concept kind filter
     * - **categories**: Concept category filter
     * @param orgId
     * @param prefix
     * @param lang
     * @param limit
     * @param requestBody
     * @returns DictionarySuggestionResponse Successful Response
     * @throws ApiError
     */
    public searchSuggestionsApiV1SearchSuggestionsGet(
        orgId: string,
        prefix: string,
        lang: ConceptTermLang = ConceptTermLang.EN,
        limit: number = 10,
        requestBody?: Body_search_suggestions_api_v1_search_suggestions_get,
    ): CancelablePromise<DictionarySuggestionResponse> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/search/suggestions',
            query: {
                'org_id': orgId,
                'prefix': prefix,
                'lang': lang,
                'limit': limit,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Validate Citations
     * Validate all citations for a concept version.
     * @param versionId
     * @param orgId Organization ID
     * @returns CitationValidationResult Successful Response
     * @throws ApiError
     */
    public validateCitationsApiV1SearchCitationsValidateVersionIdPost(
        versionId: string,
        orgId: string,
    ): CancelablePromise<CitationValidationResult> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/search/citations/validate/{version_id}',
            path: {
                'version_id': versionId,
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
     * Validate Org Citations
     * Validate citations for all published concepts in an organization.
     * @param orgId Organization ID
     * @param status
     * @returns CitationValidationResult Successful Response
     * @throws ApiError
     */
    public validateOrgCitationsApiV1SearchCitationsValidateOrgPost(
        orgId: string,
        status: string = 'published',
    ): CancelablePromise<Array<CitationValidationResult>> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/search/citations/validate-org',
            query: {
                'org_id': orgId,
                'status': status,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * List Sources
     * List knowledge sources for citation linking.
     * @param orgId Organization ID
     * @param kind
     * @param status
     * @returns any Successful Response
     * @throws ApiError
     */
    public listSourcesApiV1SearchSourcesGet(
        orgId: string,
        kind?: (string | null),
        status?: (string | null),
    ): CancelablePromise<Array<Record<string, any>>> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/search/sources',
            query: {
                'org_id': orgId,
                'kind': kind,
                'status': status,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Create Source
     * Create a knowledge source.
     * @param orgId Organization ID
     * @param kind
     * @param title
     * @param publisher
     * @param url
     * @param identifier
     * @param license
     * @param redistributionAllowed
     * @param reliability
     * @returns any Successful Response
     * @throws ApiError
     */
    public createSourceApiV1SearchSourcesPost(
        orgId: string,
        kind: string,
        title: string,
        publisher?: (string | null),
        url?: (string | null),
        identifier?: (string | null),
        license?: (string | null),
        redistributionAllowed: boolean = false,
        reliability: string = 'unverified',
    ): CancelablePromise<Record<string, any>> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/search/sources',
            query: {
                'org_id': orgId,
                'kind': kind,
                'title': title,
                'publisher': publisher,
                'url': url,
                'identifier': identifier,
                'license': license,
                'redistribution_allowed': redistributionAllowed,
                'reliability': reliability,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
}
