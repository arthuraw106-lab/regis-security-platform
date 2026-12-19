/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ReconciliationResponse } from '../models/ReconciliationResponse';
import type { UsageRecordResponse } from '../models/UsageRecordResponse';
import type { UsageSummaryResponse } from '../models/UsageSummaryResponse';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class UsageRecordsService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * Get usage summary for project
     * Returns aggregated usage statistics including costs, tokens, and breakdowns by model/provider/status.
     * @param startDate Filter by start date (ISO 8601)
     * @param endDate Filter by end date (ISO 8601)
     * @param providerId Filter by provider ID
     * @param modelId Filter by model ID
     * @param authorization
     * @param xApiKey
     * @returns UsageSummaryResponse Successful Response
     * @throws ApiError
     */
    public getUsageSummaryApiV1ProjectsProjectIdUsageUsageSummaryGet(
        startDate?: (string | null),
        endDate?: (string | null),
        providerId?: (string | null),
        modelId?: (string | null),
        authorization?: (string | null),
        xApiKey?: (string | null),
    ): CancelablePromise<UsageSummaryResponse> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/usage/usage/summary',
            headers: {
                'Authorization': authorization,
                'X-API-Key': xApiKey,
            },
            query: {
                'start_date': startDate,
                'end_date': endDate,
                'provider_id': providerId,
                'model_id': modelId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get usage summary for project
     * Returns aggregated usage statistics including costs, tokens, and breakdowns by model/provider/status.
     * @param startDate Filter by start date (ISO 8601)
     * @param endDate Filter by end date (ISO 8601)
     * @param providerId Filter by provider ID
     * @param modelId Filter by model ID
     * @param authorization
     * @param xApiKey
     * @returns UsageSummaryResponse Successful Response
     * @throws ApiError
     */
    public getUsageSummaryApiV1ProjectsProjectIdUsageUsageSummaryGet1(
        startDate?: (string | null),
        endDate?: (string | null),
        providerId?: (string | null),
        modelId?: (string | null),
        authorization?: (string | null),
        xApiKey?: (string | null),
    ): CancelablePromise<UsageSummaryResponse> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/usage/usage/summary',
            headers: {
                'Authorization': authorization,
                'X-API-Key': xApiKey,
            },
            query: {
                'start_date': startDate,
                'end_date': endDate,
                'provider_id': providerId,
                'model_id': modelId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * List usage records
     * Returns paginated usage records with optional filters.
     * @param startDate
     * @param endDate
     * @param providerId
     * @param modelId
     * @param status
     * @param limit
     * @param offset
     * @param authorization
     * @param xApiKey
     * @returns UsageRecordResponse Successful Response
     * @throws ApiError
     */
    public listUsageRecordsApiV1ProjectsProjectIdUsageUsageRecordsGet(
        startDate?: (string | null),
        endDate?: (string | null),
        providerId?: (string | null),
        modelId?: (string | null),
        status?: (string | null),
        limit: number = 100,
        offset?: number,
        authorization?: (string | null),
        xApiKey?: (string | null),
    ): CancelablePromise<Array<UsageRecordResponse>> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/usage/usage/records',
            headers: {
                'Authorization': authorization,
                'X-API-Key': xApiKey,
            },
            query: {
                'start_date': startDate,
                'end_date': endDate,
                'provider_id': providerId,
                'model_id': modelId,
                'status': status,
                'limit': limit,
                'offset': offset,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * List usage records
     * Returns paginated usage records with optional filters.
     * @param startDate
     * @param endDate
     * @param providerId
     * @param modelId
     * @param status
     * @param limit
     * @param offset
     * @param authorization
     * @param xApiKey
     * @returns UsageRecordResponse Successful Response
     * @throws ApiError
     */
    public listUsageRecordsApiV1ProjectsProjectIdUsageUsageRecordsGet1(
        startDate?: (string | null),
        endDate?: (string | null),
        providerId?: (string | null),
        modelId?: (string | null),
        status?: (string | null),
        limit: number = 100,
        offset?: number,
        authorization?: (string | null),
        xApiKey?: (string | null),
    ): CancelablePromise<Array<UsageRecordResponse>> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/usage/usage/records',
            headers: {
                'Authorization': authorization,
                'X-API-Key': xApiKey,
            },
            query: {
                'start_date': startDate,
                'end_date': endDate,
                'provider_id': providerId,
                'model_id': modelId,
                'status': status,
                'limit': limit,
                'offset': offset,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Reconcile usage with provider billing
     * Compares local usage records with provider billing data (placeholder for provider API integration).
     * @param providerId
     * @param startDate Reconciliation period start (ISO 8601)
     * @param endDate Reconciliation period end (ISO 8601)
     * @param authorization
     * @param xApiKey
     * @returns ReconciliationResponse Successful Response
     * @throws ApiError
     */
    public reconcileUsageApiV1ProjectsProjectIdUsageUsageReconcileProviderIdGet(
        providerId: string,
        startDate: string,
        endDate: string,
        authorization?: (string | null),
        xApiKey?: (string | null),
    ): CancelablePromise<ReconciliationResponse> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/usage/usage/reconcile/{provider_id}',
            path: {
                'provider_id': providerId,
            },
            headers: {
                'Authorization': authorization,
                'X-API-Key': xApiKey,
            },
            query: {
                'start_date': startDate,
                'end_date': endDate,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Reconcile usage with provider billing
     * Compares local usage records with provider billing data (placeholder for provider API integration).
     * @param providerId
     * @param startDate Reconciliation period start (ISO 8601)
     * @param endDate Reconciliation period end (ISO 8601)
     * @param authorization
     * @param xApiKey
     * @returns ReconciliationResponse Successful Response
     * @throws ApiError
     */
    public reconcileUsageApiV1ProjectsProjectIdUsageUsageReconcileProviderIdGet1(
        providerId: string,
        startDate: string,
        endDate: string,
        authorization?: (string | null),
        xApiKey?: (string | null),
    ): CancelablePromise<ReconciliationResponse> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/usage/usage/reconcile/{provider_id}',
            path: {
                'provider_id': providerId,
            },
            headers: {
                'Authorization': authorization,
                'X-API-Key': xApiKey,
            },
            query: {
                'start_date': startDate,
                'end_date': endDate,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get a single usage record
     * Returns a specific usage record by ID.
     * @param recordId
     * @param authorization
     * @param xApiKey
     * @returns UsageRecordResponse Successful Response
     * @throws ApiError
     */
    public getUsageRecordApiV1ProjectsProjectIdUsageUsageRecordsRecordIdGet(
        recordId: string,
        authorization?: (string | null),
        xApiKey?: (string | null),
    ): CancelablePromise<UsageRecordResponse> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/usage/usage/records/{record_id}',
            path: {
                'record_id': recordId,
            },
            headers: {
                'Authorization': authorization,
                'X-API-Key': xApiKey,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get a single usage record
     * Returns a specific usage record by ID.
     * @param recordId
     * @param authorization
     * @param xApiKey
     * @returns UsageRecordResponse Successful Response
     * @throws ApiError
     */
    public getUsageRecordApiV1ProjectsProjectIdUsageUsageRecordsRecordIdGet1(
        recordId: string,
        authorization?: (string | null),
        xApiKey?: (string | null),
    ): CancelablePromise<UsageRecordResponse> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/usage/usage/records/{record_id}',
            path: {
                'record_id': recordId,
            },
            headers: {
                'Authorization': authorization,
                'X-API-Key': xApiKey,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
}
