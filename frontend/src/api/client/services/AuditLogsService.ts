/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { AuditLogRead } from '../models/AuditLogRead';
import type { PaginatedResponse_AuditLogRead_ } from '../models/PaginatedResponse_AuditLogRead_';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class AuditLogsService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * List Audit Logs
     * List audit logs for a project.
     * @param projectId
     * @param page
     * @param pageSize
     * @param action
     * @returns PaginatedResponse_AuditLogRead_ Successful Response
     * @throws ApiError
     */
    public listAuditLogsApiV1ProjectsProjectIdAuditLogsGet(
        projectId: string,
        page: number = 1,
        pageSize: number = 50,
        action?: (string | null),
    ): CancelablePromise<PaginatedResponse_AuditLogRead_> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/audit-logs',
            path: {
                'project_id': projectId,
            },
            query: {
                'page': page,
                'page_size': pageSize,
                'action': action,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get Audit Log
     * Get audit log by ID.
     * @param projectId
     * @param logId
     * @returns AuditLogRead Successful Response
     * @throws ApiError
     */
    public getAuditLogApiV1ProjectsProjectIdAuditLogsLogIdGet(
        projectId: string,
        logId: string,
    ): CancelablePromise<AuditLogRead> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/audit-logs/{log_id}',
            path: {
                'project_id': projectId,
                'log_id': logId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
}
