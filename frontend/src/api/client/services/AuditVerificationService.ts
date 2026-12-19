/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { PaginatedResponse_dict_ } from '../models/PaginatedResponse_dict_';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class AuditVerificationService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * Create Audit Verification
     * Trigger an audit verification job (admin only).
     * @param projectId
     * @param verificationType
     * @returns any Successful Response
     * @throws ApiError
     */
    public createAuditVerificationApiV1AuditVerificationsPost(
        projectId?: (string | null),
        verificationType: string = 'full',
    ): CancelablePromise<Record<string, any>> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/audit/verifications',
            query: {
                'project_id': projectId,
                'verification_type': verificationType,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * List Audit Verifications
     * List audit verification jobs.
     * @param page
     * @param pageSize
     * @param projectId
     * @param status
     * @returns PaginatedResponse_dict_ Successful Response
     * @throws ApiError
     */
    public listAuditVerificationsApiV1AuditVerificationsGet(
        page: number = 1,
        pageSize: number = 20,
        projectId?: (string | null),
        status?: (string | null),
    ): CancelablePromise<PaginatedResponse_dict_> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/audit/verifications',
            query: {
                'page': page,
                'page_size': pageSize,
                'project_id': projectId,
                'status': status,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get Audit Verification
     * Get a specific audit verification job.
     * @param verificationId
     * @returns any Successful Response
     * @throws ApiError
     */
    public getAuditVerificationApiV1AuditVerificationsVerificationIdGet(
        verificationId: string,
    ): CancelablePromise<Record<string, any>> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/audit/verifications/{verification_id}',
            path: {
                'verification_id': verificationId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
}
