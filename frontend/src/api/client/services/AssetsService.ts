/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { AssetCreate } from '../models/AssetCreate';
import type { AssetRead } from '../models/AssetRead';
import type { AssetUpdate } from '../models/AssetUpdate';
import type { AssetWithScopeAssets } from '../models/AssetWithScopeAssets';
import type { PaginatedResponse_AssetRead_ } from '../models/PaginatedResponse_AssetRead_';
import type { PaginatedResponse_ScopeAssetRead_ } from '../models/PaginatedResponse_ScopeAssetRead_';
import type { ScopeAssetCreate } from '../models/ScopeAssetCreate';
import type { ScopeAssetRead } from '../models/ScopeAssetRead';
import type { ScopeAssetUpdate } from '../models/ScopeAssetUpdate';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class AssetsService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * Create Asset
     * Create a new asset in the project.
     * @param projectId
     * @param requestBody
     * @returns AssetRead Successful Response
     * @throws ApiError
     */
    public createAssetApiV1ProjectsProjectIdAssetsPost(
        projectId: string,
        requestBody: AssetCreate,
    ): CancelablePromise<AssetRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/assets',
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
     * List Assets
     * List assets in the project.
     * @param projectId
     * @param page
     * @param pageSize
     * @param kind Filter by asset kind
     * @param status Filter by asset status
     * @returns PaginatedResponse_AssetRead_ Successful Response
     * @throws ApiError
     */
    public listAssetsApiV1ProjectsProjectIdAssetsGet(
        projectId: string,
        page: number = 1,
        pageSize: number = 20,
        kind?: (string | null),
        status?: (string | null),
    ): CancelablePromise<PaginatedResponse_AssetRead_> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/assets',
            path: {
                'project_id': projectId,
            },
            query: {
                'page': page,
                'page_size': pageSize,
                'kind': kind,
                'status': status,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get Asset
     * Get asset by ID with its scope associations.
     * @param projectId
     * @param assetId
     * @returns AssetWithScopeAssets Successful Response
     * @throws ApiError
     */
    public getAssetApiV1ProjectsProjectIdAssetsAssetIdGet(
        projectId: string,
        assetId: string,
    ): CancelablePromise<AssetWithScopeAssets> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/assets/{asset_id}',
            path: {
                'project_id': projectId,
                'asset_id': assetId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Update Asset
     * Update an asset.
     * @param projectId
     * @param assetId
     * @param requestBody
     * @returns AssetRead Successful Response
     * @throws ApiError
     */
    public updateAssetApiV1ProjectsProjectIdAssetsAssetIdPatch(
        projectId: string,
        assetId: string,
        requestBody: AssetUpdate,
    ): CancelablePromise<AssetRead> {
        return this.httpRequest.request({
            method: 'PATCH',
            url: '/api/v1/projects/{project_id}/assets/{asset_id}',
            path: {
                'project_id': projectId,
                'asset_id': assetId,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Delete Asset
     * Delete an asset.
     * @param projectId
     * @param assetId
     * @returns void
     * @throws ApiError
     */
    public deleteAssetApiV1ProjectsProjectIdAssetsAssetIdDelete(
        projectId: string,
        assetId: string,
    ): CancelablePromise<void> {
        return this.httpRequest.request({
            method: 'DELETE',
            url: '/api/v1/projects/{project_id}/assets/{asset_id}',
            path: {
                'project_id': projectId,
                'asset_id': assetId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Add Asset To Scope
     * Associate an asset with a scope.
     * @param projectId
     * @param assetId
     * @param requestBody
     * @returns ScopeAssetRead Successful Response
     * @throws ApiError
     */
    public addAssetToScopeApiV1ProjectsProjectIdAssetsAssetIdScopesPost(
        projectId: string,
        assetId: string,
        requestBody: ScopeAssetCreate,
    ): CancelablePromise<ScopeAssetRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/assets/{asset_id}/scopes',
            path: {
                'project_id': projectId,
                'asset_id': assetId,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * List Scope Assets
     * List assets associated with a scope.
     * @param projectId
     * @param scopeId
     * @param page
     * @param pageSize
     * @returns PaginatedResponse_ScopeAssetRead_ Successful Response
     * @throws ApiError
     */
    public listScopeAssetsApiV1ProjectsProjectIdAssetsScopesScopeIdAssetsGet(
        projectId: string,
        scopeId: string,
        page: number = 1,
        pageSize: number = 20,
    ): CancelablePromise<PaginatedResponse_ScopeAssetRead_> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/assets/scopes/{scope_id}/assets',
            path: {
                'project_id': projectId,
                'scope_id': scopeId,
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
     * Add Asset To Scope V2
     * Add an asset to a scope.
     * @param projectId
     * @param scopeId
     * @param requestBody
     * @returns ScopeAssetRead Successful Response
     * @throws ApiError
     */
    public addAssetToScopeV2ApiV1ProjectsProjectIdAssetsScopesScopeIdAssetsPost(
        projectId: string,
        scopeId: string,
        requestBody: ScopeAssetCreate,
    ): CancelablePromise<ScopeAssetRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/assets/scopes/{scope_id}/assets',
            path: {
                'project_id': projectId,
                'scope_id': scopeId,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get Scope Asset
     * Get a specific scope-asset association.
     * @param projectId
     * @param scopeId
     * @param assetId
     * @returns ScopeAssetRead Successful Response
     * @throws ApiError
     */
    public getScopeAssetApiV1ProjectsProjectIdAssetsScopesScopeIdAssetsAssetIdGet(
        projectId: string,
        scopeId: string,
        assetId: string,
    ): CancelablePromise<ScopeAssetRead> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/assets/scopes/{scope_id}/assets/{asset_id}',
            path: {
                'project_id': projectId,
                'scope_id': scopeId,
                'asset_id': assetId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Update Scope Asset
     * Update a scope-asset association (inclusion type).
     * @param projectId
     * @param scopeId
     * @param assetId
     * @param requestBody
     * @returns ScopeAssetRead Successful Response
     * @throws ApiError
     */
    public updateScopeAssetApiV1ProjectsProjectIdAssetsScopesScopeIdAssetsAssetIdPatch(
        projectId: string,
        scopeId: string,
        assetId: string,
        requestBody: ScopeAssetUpdate,
    ): CancelablePromise<ScopeAssetRead> {
        return this.httpRequest.request({
            method: 'PATCH',
            url: '/api/v1/projects/{project_id}/assets/scopes/{scope_id}/assets/{asset_id}',
            path: {
                'project_id': projectId,
                'scope_id': scopeId,
                'asset_id': assetId,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Remove Asset From Scope
     * Remove an asset from a scope.
     * @param projectId
     * @param scopeId
     * @param assetId
     * @returns void
     * @throws ApiError
     */
    public removeAssetFromScopeApiV1ProjectsProjectIdAssetsScopesScopeIdAssetsAssetIdDelete(
        projectId: string,
        scopeId: string,
        assetId: string,
    ): CancelablePromise<void> {
        return this.httpRequest.request({
            method: 'DELETE',
            url: '/api/v1/projects/{project_id}/assets/scopes/{scope_id}/assets/{asset_id}',
            path: {
                'project_id': projectId,
                'scope_id': scopeId,
                'asset_id': assetId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
}
