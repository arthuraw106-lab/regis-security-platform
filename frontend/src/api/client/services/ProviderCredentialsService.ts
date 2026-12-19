/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ProviderCredentialCreate } from '../models/ProviderCredentialCreate';
import type { ProviderCredentialRead } from '../models/ProviderCredentialRead';
import type { ProviderCredentialUpdate } from '../models/ProviderCredentialUpdate';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class ProviderCredentialsService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * Store encrypted provider credential
     * Store an encrypted provider API key for the project.
     * @param projectId
     * @param requestBody
     * @returns ProviderCredentialRead Successful Response
     * @throws ApiError
     */
    public createProviderCredentialApiV1ProjectsProjectIdProvidersCredentialsPost(
        projectId: string,
        requestBody: ProviderCredentialCreate,
    ): CancelablePromise<ProviderCredentialRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/providers/credentials',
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
     * List provider credentials
     * List all provider credentials for the project (without API keys).
     * @param projectId
     * @returns ProviderCredentialRead Successful Response
     * @throws ApiError
     */
    public listProviderCredentialsApiV1ProjectsProjectIdProvidersCredentialsGet(
        projectId: string,
    ): CancelablePromise<Array<ProviderCredentialRead>> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/providers/credentials',
            path: {
                'project_id': projectId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get provider credential
     * Get a provider credential (without API key).
     * @param projectId
     * @param providerId
     * @param label
     * @returns ProviderCredentialRead Successful Response
     * @throws ApiError
     */
    public getProviderCredentialApiV1ProjectsProjectIdProvidersCredentialsProviderIdGet(
        projectId: string,
        providerId: string,
        label?: (string | null),
    ): CancelablePromise<ProviderCredentialRead> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/providers/credentials/{provider_id}',
            path: {
                'project_id': projectId,
                'provider_id': providerId,
            },
            query: {
                'label': label,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Update provider credential
     * Update a provider credential (replaces the API key).
     * @param projectId
     * @param providerId
     * @param requestBody
     * @param label
     * @returns ProviderCredentialRead Successful Response
     * @throws ApiError
     */
    public updateProviderCredentialApiV1ProjectsProjectIdProvidersCredentialsProviderIdPatch(
        projectId: string,
        providerId: string,
        requestBody: ProviderCredentialUpdate,
        label?: (string | null),
    ): CancelablePromise<ProviderCredentialRead> {
        return this.httpRequest.request({
            method: 'PATCH',
            url: '/api/v1/projects/{project_id}/providers/credentials/{provider_id}',
            path: {
                'project_id': projectId,
                'provider_id': providerId,
            },
            query: {
                'label': label,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Delete provider credential
     * Delete a provider credential.
     * @param projectId
     * @param providerId
     * @param label
     * @returns void
     * @throws ApiError
     */
    public deleteProviderCredentialApiV1ProjectsProjectIdProvidersCredentialsProviderIdDelete(
        projectId: string,
        providerId: string,
        label?: (string | null),
    ): CancelablePromise<void> {
        return this.httpRequest.request({
            method: 'DELETE',
            url: '/api/v1/projects/{project_id}/providers/credentials/{provider_id}',
            path: {
                'project_id': projectId,
                'provider_id': providerId,
            },
            query: {
                'label': label,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
}
