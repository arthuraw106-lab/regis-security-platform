/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { PaginatedResponse_ProjectScopeRead_ } from '../models/PaginatedResponse_ProjectScopeRead_';
import type { ProjectScopeCreate } from '../models/ProjectScopeCreate';
import type { ProjectScopeRead } from '../models/ProjectScopeRead';
import type { ProjectScopeUpdate } from '../models/ProjectScopeUpdate';
import type { ScopeStatus } from '../models/ScopeStatus';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class ScopesService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * Create Scope
     * Create a new project scope (starts as draft).
     * @param projectId
     * @param requestBody
     * @returns ProjectScopeRead Successful Response
     * @throws ApiError
     */
    public createScopeApiV1ProjectsProjectIdScopesPost(
        projectId: string,
        requestBody: ProjectScopeCreate,
    ): CancelablePromise<ProjectScopeRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/scopes',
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
     * List Scopes
     * List project scopes with pagination.
     * @param projectId
     * @param page
     * @param pageSize
     * @param status
     * @param includeSuperseded
     * @returns PaginatedResponse_ProjectScopeRead_ Successful Response
     * @throws ApiError
     */
    public listScopesApiV1ProjectsProjectIdScopesGet(
        projectId: string,
        page: number = 1,
        pageSize: number = 20,
        status?: (ScopeStatus | null),
        includeSuperseded: boolean = false,
    ): CancelablePromise<PaginatedResponse_ProjectScopeRead_> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/scopes',
            path: {
                'project_id': projectId,
            },
            query: {
                'page': page,
                'page_size': pageSize,
                'status': status,
                'include_superseded': includeSuperseded,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get Scope
     * Get a specific scope by ID.
     * @param projectId
     * @param scopeId
     * @returns ProjectScopeRead Successful Response
     * @throws ApiError
     */
    public getScopeApiV1ProjectsProjectIdScopesScopeIdGet(
        projectId: string,
        scopeId: string,
    ): CancelablePromise<ProjectScopeRead> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/scopes/{scope_id}',
            path: {
                'project_id': projectId,
                'scope_id': scopeId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Update Scope
     * Update a scope (only if draft or pending_approval).
     * @param projectId
     * @param scopeId
     * @param requestBody
     * @returns ProjectScopeRead Successful Response
     * @throws ApiError
     */
    public updateScopeApiV1ProjectsProjectIdScopesScopeIdPatch(
        projectId: string,
        scopeId: string,
        requestBody: ProjectScopeUpdate,
    ): CancelablePromise<ProjectScopeRead> {
        return this.httpRequest.request({
            method: 'PATCH',
            url: '/api/v1/projects/{project_id}/scopes/{scope_id}',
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
     * Submit Scope For Approval
     * Submit a draft scope for approval.
     * @param projectId
     * @param scopeId
     * @returns ProjectScopeRead Successful Response
     * @throws ApiError
     */
    public submitScopeForApprovalApiV1ProjectsProjectIdScopesScopeIdSubmitPost(
        projectId: string,
        scopeId: string,
    ): CancelablePromise<ProjectScopeRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/scopes/{scope_id}/submit',
            path: {
                'project_id': projectId,
                'scope_id': scopeId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Approve Scope
     * Approve a pending scope.
     * @param projectId
     * @param scopeId
     * @returns ProjectScopeRead Successful Response
     * @throws ApiError
     */
    public approveScopeApiV1ProjectsProjectIdScopesScopeIdApprovePost(
        projectId: string,
        scopeId: string,
    ): CancelablePromise<ProjectScopeRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/scopes/{scope_id}/approve',
            path: {
                'project_id': projectId,
                'scope_id': scopeId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Reject Scope
     * Reject a pending scope.
     * @param projectId
     * @param scopeId
     * @returns ProjectScopeRead Successful Response
     * @throws ApiError
     */
    public rejectScopeApiV1ProjectsProjectIdScopesScopeIdRejectPost(
        projectId: string,
        scopeId: string,
    ): CancelablePromise<ProjectScopeRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/scopes/{scope_id}/reject',
            path: {
                'project_id': projectId,
                'scope_id': scopeId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Supersede Scope
     * Create a new version that supersedes the current scope.
     * @param projectId
     * @param scopeId
     * @param requestBody
     * @returns ProjectScopeRead Successful Response
     * @throws ApiError
     */
    public supersedeScopeApiV1ProjectsProjectIdScopesScopeIdSupersedePost(
        projectId: string,
        scopeId: string,
        requestBody: ProjectScopeCreate,
    ): CancelablePromise<ProjectScopeRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/scopes/{scope_id}/supersede',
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
}
