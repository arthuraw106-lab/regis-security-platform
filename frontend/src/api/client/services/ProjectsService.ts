/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { PaginatedResponse_ProjectMemberRead_ } from '../models/PaginatedResponse_ProjectMemberRead_';
import type { PaginatedResponse_ProjectRead_ } from '../models/PaginatedResponse_ProjectRead_';
import type { ProjectCreate } from '../models/ProjectCreate';
import type { ProjectMemberCreate } from '../models/ProjectMemberCreate';
import type { ProjectMemberRead } from '../models/ProjectMemberRead';
import type { ProjectMemberUpdate } from '../models/ProjectMemberUpdate';
import type { ProjectRead } from '../models/ProjectRead';
import type { ProjectUpdate } from '../models/ProjectUpdate';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class ProjectsService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * Create Project
     * Create a new project.
     * @param requestBody
     * @returns ProjectRead Successful Response
     * @throws ApiError
     */
    public createProjectApiV1ProjectsPost(
        requestBody: ProjectCreate,
    ): CancelablePromise<ProjectRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects',
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * List Projects
     * List projects accessible to the current user.
     * @param page
     * @param pageSize
     * @returns PaginatedResponse_ProjectRead_ Successful Response
     * @throws ApiError
     */
    public listProjectsApiV1ProjectsGet(
        page: number = 1,
        pageSize: number = 20,
    ): CancelablePromise<PaginatedResponse_ProjectRead_> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects',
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
     * Get Project
     * Get project by ID.
     * @param projectId
     * @returns ProjectRead Successful Response
     * @throws ApiError
     */
    public getProjectApiV1ProjectsProjectIdGet(
        projectId: string,
    ): CancelablePromise<ProjectRead> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}',
            path: {
                'project_id': projectId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Update Project
     * Update project (owner only).
     * @param projectId
     * @param requestBody
     * @returns ProjectRead Successful Response
     * @throws ApiError
     */
    public updateProjectApiV1ProjectsProjectIdPatch(
        projectId: string,
        requestBody: ProjectUpdate,
    ): CancelablePromise<ProjectRead> {
        return this.httpRequest.request({
            method: 'PATCH',
            url: '/api/v1/projects/{project_id}',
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
     * Delete Project
     * Delete project (owner only).
     * @param projectId
     * @returns void
     * @throws ApiError
     */
    public deleteProjectApiV1ProjectsProjectIdDelete(
        projectId: string,
    ): CancelablePromise<void> {
        return this.httpRequest.request({
            method: 'DELETE',
            url: '/api/v1/projects/{project_id}',
            path: {
                'project_id': projectId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Add Project Member
     * Add a member to the project (owner only).
     * @param projectId
     * @param requestBody
     * @returns ProjectMemberRead Successful Response
     * @throws ApiError
     */
    public addProjectMemberApiV1ProjectsProjectIdMembersPost(
        projectId: string,
        requestBody: ProjectMemberCreate,
    ): CancelablePromise<ProjectMemberRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/members',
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
     * List Project Members
     * List project members.
     * @param projectId
     * @param page
     * @param pageSize
     * @returns PaginatedResponse_ProjectMemberRead_ Successful Response
     * @throws ApiError
     */
    public listProjectMembersApiV1ProjectsProjectIdMembersGet(
        projectId: string,
        page: number = 1,
        pageSize: number = 20,
    ): CancelablePromise<PaginatedResponse_ProjectMemberRead_> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/members',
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
     * Get Project Member
     * Get a specific project member.
     * @param projectId
     * @param memberId
     * @returns ProjectMemberRead Successful Response
     * @throws ApiError
     */
    public getProjectMemberApiV1ProjectsProjectIdMembersMemberIdGet(
        projectId: string,
        memberId: string,
    ): CancelablePromise<ProjectMemberRead> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/members/{member_id}',
            path: {
                'project_id': projectId,
                'member_id': memberId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Update Project Member
     * Update a project member's role or scopes (owner only).
     * @param projectId
     * @param memberId
     * @param requestBody
     * @returns ProjectMemberRead Successful Response
     * @throws ApiError
     */
    public updateProjectMemberApiV1ProjectsProjectIdMembersMemberIdPatch(
        projectId: string,
        memberId: string,
        requestBody: ProjectMemberUpdate,
    ): CancelablePromise<ProjectMemberRead> {
        return this.httpRequest.request({
            method: 'PATCH',
            url: '/api/v1/projects/{project_id}/members/{member_id}',
            path: {
                'project_id': projectId,
                'member_id': memberId,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Remove Project Member
     * Remove a member from the project (owner only).
     * @param projectId
     * @param memberId
     * @returns void
     * @throws ApiError
     */
    public removeProjectMemberApiV1ProjectsProjectIdMembersMemberIdDelete(
        projectId: string,
        memberId: string,
    ): CancelablePromise<void> {
        return this.httpRequest.request({
            method: 'DELETE',
            url: '/api/v1/projects/{project_id}/members/{member_id}',
            path: {
                'project_id': projectId,
                'member_id': memberId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
}
