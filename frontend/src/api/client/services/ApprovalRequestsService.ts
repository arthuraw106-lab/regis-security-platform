/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ApprovalRequestCreate } from '../models/ApprovalRequestCreate';
import type { ApprovalRequestRead } from '../models/ApprovalRequestRead';
import type { ApprovalRequestUpdate } from '../models/ApprovalRequestUpdate';
import type { ApprovalStatus } from '../models/ApprovalStatus';
import type { PaginatedResponse_ApprovalRequestRead_ } from '../models/PaginatedResponse_ApprovalRequestRead_';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class ApprovalRequestsService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * Create Approval Request
     * Create a new approval request.
     * @param projectId
     * @param requestBody
     * @returns ApprovalRequestRead Successful Response
     * @throws ApiError
     */
    public createApprovalRequestApiV1ProjectsProjectIdApprovalRequestsPost(
        projectId: string,
        requestBody: ApprovalRequestCreate,
    ): CancelablePromise<ApprovalRequestRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/approval-requests',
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
     * List Approval Requests
     * List approval requests with pagination.
     * @param projectId
     * @param page
     * @param pageSize
     * @param status
     * @param scopeId
     * @returns PaginatedResponse_ApprovalRequestRead_ Successful Response
     * @throws ApiError
     */
    public listApprovalRequestsApiV1ProjectsProjectIdApprovalRequestsGet(
        projectId: string,
        page: number = 1,
        pageSize: number = 20,
        status?: (ApprovalStatus | null),
        scopeId?: (string | null),
    ): CancelablePromise<PaginatedResponse_ApprovalRequestRead_> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/approval-requests',
            path: {
                'project_id': projectId,
            },
            query: {
                'page': page,
                'page_size': pageSize,
                'status': status,
                'scope_id': scopeId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get Approval Request
     * Get a specific approval request by ID.
     * @param projectId
     * @param requestId
     * @returns ApprovalRequestRead Successful Response
     * @throws ApiError
     */
    public getApprovalRequestApiV1ProjectsProjectIdApprovalRequestsRequestIdGet(
        projectId: string,
        requestId: string,
    ): CancelablePromise<ApprovalRequestRead> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/approval-requests/{request_id}',
            path: {
                'project_id': projectId,
                'request_id': requestId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Update Approval Request
     * Update an approval request (only if pending and by requester).
     * @param projectId
     * @param requestId
     * @param requestBody
     * @returns ApprovalRequestRead Successful Response
     * @throws ApiError
     */
    public updateApprovalRequestApiV1ProjectsProjectIdApprovalRequestsRequestIdPatch(
        projectId: string,
        requestId: string,
        requestBody: ApprovalRequestUpdate,
    ): CancelablePromise<ApprovalRequestRead> {
        return this.httpRequest.request({
            method: 'PATCH',
            url: '/api/v1/projects/{project_id}/approval-requests/{request_id}',
            path: {
                'project_id': projectId,
                'request_id': requestId,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Approve Approval Request
     * Approve an approval request (requires project admin/owner).
     * @param projectId
     * @param requestId
     * @param reason
     * @returns ApprovalRequestRead Successful Response
     * @throws ApiError
     */
    public approveApprovalRequestApiV1ProjectsProjectIdApprovalRequestsRequestIdApprovePost(
        projectId: string,
        requestId: string,
        reason?: (string | null),
    ): CancelablePromise<ApprovalRequestRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/approval-requests/{request_id}/approve',
            path: {
                'project_id': projectId,
                'request_id': requestId,
            },
            query: {
                'reason': reason,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Reject Approval Request
     * Reject an approval request (requires project admin/owner).
     * @param projectId
     * @param requestId
     * @param reason
     * @returns ApprovalRequestRead Successful Response
     * @throws ApiError
     */
    public rejectApprovalRequestApiV1ProjectsProjectIdApprovalRequestsRequestIdRejectPost(
        projectId: string,
        requestId: string,
        reason?: (string | null),
    ): CancelablePromise<ApprovalRequestRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/approval-requests/{request_id}/reject',
            path: {
                'project_id': projectId,
                'request_id': requestId,
            },
            query: {
                'reason': reason,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Consume Approval Request
     * Mark an approved request as consumed (used).
     * @param projectId
     * @param requestId
     * @returns ApprovalRequestRead Successful Response
     * @throws ApiError
     */
    public consumeApprovalRequestApiV1ProjectsProjectIdApprovalRequestsRequestIdConsumePost(
        projectId: string,
        requestId: string,
    ): CancelablePromise<ApprovalRequestRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/approval-requests/{request_id}/consume',
            path: {
                'project_id': projectId,
                'request_id': requestId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Supersede Approval Request
     * Create a new request that supersedes the current one.
     * @param projectId
     * @param requestId
     * @param requestBody
     * @returns ApprovalRequestRead Successful Response
     * @throws ApiError
     */
    public supersedeApprovalRequestApiV1ProjectsProjectIdApprovalRequestsRequestIdSupersedePost(
        projectId: string,
        requestId: string,
        requestBody: ApprovalRequestCreate,
    ): CancelablePromise<ApprovalRequestRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/approval-requests/{request_id}/supersede',
            path: {
                'project_id': projectId,
                'request_id': requestId,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
}
