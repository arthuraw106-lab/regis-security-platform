/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ProjectBudgetRead } from '../models/ProjectBudgetRead';
import type { ProjectBudgetUpdate } from '../models/ProjectBudgetUpdate';
import type { UsageSummary } from '../models/UsageSummary';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class UsageService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * Get Usage Summary
     * Get usage summary for a project.
     * @param projectId
     * @param startDate Start date for usage period (ISO format)
     * @param endDate End date for usage period (ISO format)
     * @returns UsageSummary Successful Response
     * @throws ApiError
     */
    public getUsageSummaryApiV1ProjectsProjectIdUsageSummaryGet(
        projectId: string,
        startDate?: (string | null),
        endDate?: (string | null),
    ): CancelablePromise<UsageSummary> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/usage/summary',
            path: {
                'project_id': projectId,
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
     * Get Project Budget
     * Get project budget information.
     * @param projectId
     * @returns ProjectBudgetRead Successful Response
     * @throws ApiError
     */
    public getProjectBudgetApiV1ProjectsProjectIdUsageBudgetGet(
        projectId: string,
    ): CancelablePromise<ProjectBudgetRead> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/usage/budget',
            path: {
                'project_id': projectId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Update Project Budget
     * Update project budget limits (owner only).
     * @param projectId
     * @param requestBody
     * @returns ProjectBudgetRead Successful Response
     * @throws ApiError
     */
    public updateProjectBudgetApiV1ProjectsProjectIdUsageBudgetPatch(
        projectId: string,
        requestBody: ProjectBudgetUpdate,
    ): CancelablePromise<ProjectBudgetRead> {
        return this.httpRequest.request({
            method: 'PATCH',
            url: '/api/v1/projects/{project_id}/usage/budget',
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
}
