/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { IdempotencyKeyRead } from '../models/IdempotencyKeyRead';
import type { PaginatedResponse_IdempotencyKeyRead_ } from '../models/PaginatedResponse_IdempotencyKeyRead_';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class IdempotencyService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * List Idempotency Keys
     * List idempotency keys for a project.
     * @param projectId
     * @param page
     * @param pageSize
     * @returns PaginatedResponse_IdempotencyKeyRead_ Successful Response
     * @throws ApiError
     */
    public listIdempotencyKeysApiV1ProjectsProjectIdIdempotencyGet(
        projectId: string,
        page: number = 1,
        pageSize: number = 50,
    ): CancelablePromise<PaginatedResponse_IdempotencyKeyRead_> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/idempotency',
            path: {
                'project_id': projectId,
            },
            query: {
                'page': page,
                'page_size': pageSize,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get Idempotency Key
     * Get idempotency key by ID.
     * @param projectId
     * @param keyId
     * @returns IdempotencyKeyRead Successful Response
     * @throws ApiError
     */
    public getIdempotencyKeyApiV1ProjectsProjectIdIdempotencyKeyIdGet(
        projectId: string,
        keyId: string,
    ): CancelablePromise<IdempotencyKeyRead> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/idempotency/{key_id}',
            path: {
                'project_id': projectId,
                'key_id': keyId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Delete Idempotency Key
     * Delete idempotency key.
     * @param projectId
     * @param keyId
     * @returns void
     * @throws ApiError
     */
    public deleteIdempotencyKeyApiV1ProjectsProjectIdIdempotencyKeyIdDelete(
        projectId: string,
        keyId: string,
    ): CancelablePromise<void> {
        return this.httpRequest.request({
            method: 'DELETE',
            url: '/api/v1/projects/{project_id}/idempotency/{key_id}',
            path: {
                'project_id': projectId,
                'key_id': keyId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
}
