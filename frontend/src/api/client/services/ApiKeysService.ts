/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { APIKeyCreate } from '../models/APIKeyCreate';
import type { APIKeyCreateResponse } from '../models/APIKeyCreateResponse';
import type { APIKeyRead } from '../models/APIKeyRead';
import type { APIKeyUpdate } from '../models/APIKeyUpdate';
import type { PaginatedResponse_APIKeyRead_ } from '../models/PaginatedResponse_APIKeyRead_';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class ApiKeysService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * Create Api Key
     * Create a new API key for a project.
     * @param projectId
     * @param requestBody
     * @returns APIKeyCreateResponse Successful Response
     * @throws ApiError
     */
    public createApiKeyApiV1ProjectsProjectIdApiKeysPost(
        projectId: string,
        requestBody: APIKeyCreate,
    ): CancelablePromise<APIKeyCreateResponse> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/api-keys',
            path: {
                'project_id': projectId,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * List Api Keys
     * List API keys for a project.
     * @param projectId
     * @param page
     * @param pageSize
     * @returns PaginatedResponse_APIKeyRead_ Successful Response
     * @throws ApiError
     */
    public listApiKeysApiV1ProjectsProjectIdApiKeysGet(
        projectId: string,
        page: number = 1,
        pageSize: number = 20,
    ): CancelablePromise<PaginatedResponse_APIKeyRead_> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/api-keys',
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
     * Get Api Key
     * Get API key by ID.
     * @param projectId
     * @param keyId
     * @returns APIKeyRead Successful Response
     * @throws ApiError
     */
    public getApiKeyApiV1ProjectsProjectIdApiKeysKeyIdGet(
        projectId: string,
        keyId: string,
    ): CancelablePromise<APIKeyRead> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/api-keys/{key_id}',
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
     * Update Api Key
     * Enable/disable API key.
     * @param projectId
     * @param keyId
     * @param requestBody
     * @returns APIKeyRead Successful Response
     * @throws ApiError
     */
    public updateApiKeyApiV1ProjectsProjectIdApiKeysKeyIdPatch(
        projectId: string,
        keyId: string,
        requestBody: APIKeyUpdate,
    ): CancelablePromise<APIKeyRead> {
        return this.httpRequest.request({
            method: 'PATCH',
            url: '/api/v1/projects/{project_id}/api-keys/{key_id}',
            path: {
                'project_id': projectId,
                'key_id': keyId,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Delete Api Key
     * Delete API key.
     * @param projectId
     * @param keyId
     * @returns void
     * @throws ApiError
     */
    public deleteApiKeyApiV1ProjectsProjectIdApiKeysKeyIdDelete(
        projectId: string,
        keyId: string,
    ): CancelablePromise<void> {
        return this.httpRequest.request({
            method: 'DELETE',
            url: '/api/v1/projects/{project_id}/api-keys/{key_id}',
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
