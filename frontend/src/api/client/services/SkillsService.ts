/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { SkillApprovalRequest } from '../models/SkillApprovalRequest';
import type { SkillCategory } from '../models/SkillCategory';
import type { SkillCreate } from '../models/SkillCreate';
import type { SkillListResponse } from '../models/SkillListResponse';
import type { SkillManifestSchema } from '../models/SkillManifestSchema';
import type { SkillRead } from '../models/SkillRead';
import type { SkillStatus } from '../models/SkillStatus';
import type { SkillSyncResponse } from '../models/SkillSyncResponse';
import type { SkillUpdate } from '../models/SkillUpdate';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class SkillsService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * Sync Skills
     * Sync first-party skills to project.
     * @param projectId
     * @returns SkillSyncResponse Successful Response
     * @throws ApiError
     */
    public syncSkillsApiV1ProjectsProjectIdSkillsSyncPost(
        projectId: string,
    ): CancelablePromise<SkillSyncResponse> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/skills/sync',
            path: {
                'project_id': projectId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Create Skill
     * Create a new skill definition.
     * @param projectId
     * @param requestBody
     * @returns SkillRead Successful Response
     * @throws ApiError
     */
    public createSkillApiV1ProjectsProjectIdSkillsPost(
        projectId: string,
        requestBody: SkillCreate,
    ): CancelablePromise<SkillRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/skills',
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
     * List Skills
     * List skills for project.
     * @param projectId
     * @param category
     * @param status
     * @param page
     * @param pageSize
     * @returns SkillListResponse Successful Response
     * @throws ApiError
     */
    public listSkillsApiV1ProjectsProjectIdSkillsGet(
        projectId: string,
        category?: (SkillCategory | null),
        status?: (SkillStatus | null),
        page: number = 1,
        pageSize: number = 20,
    ): CancelablePromise<SkillListResponse> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/skills',
            path: {
                'project_id': projectId,
            },
            query: {
                'category': category,
                'status': status,
                'page': page,
                'page_size': pageSize,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get Skill
     * Get skill by ID.
     * @param skillId
     * @param projectId
     * @returns SkillRead Successful Response
     * @throws ApiError
     */
    public getSkillApiV1ProjectsProjectIdSkillsSkillIdGet(
        skillId: string,
        projectId: string,
    ): CancelablePromise<SkillRead> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/skills/{skill_id}',
            path: {
                'skill_id': skillId,
                'project_id': projectId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Update Skill
     * Update skill (only in DRAFT status).
     * @param skillId
     * @param projectId
     * @param requestBody
     * @returns SkillRead Successful Response
     * @throws ApiError
     */
    public updateSkillApiV1ProjectsProjectIdSkillsSkillIdPatch(
        skillId: string,
        projectId: string,
        requestBody: SkillUpdate,
    ): CancelablePromise<SkillRead> {
        return this.httpRequest.request({
            method: 'PATCH',
            url: '/api/v1/projects/{project_id}/skills/{skill_id}',
            path: {
                'skill_id': skillId,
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
     * Delete Skill
     * Delete a skill (only DRAFT or REJECTED).
     * @param skillId
     * @param projectId
     * @returns void
     * @throws ApiError
     */
    public deleteSkillApiV1ProjectsProjectIdSkillsSkillIdDelete(
        skillId: string,
        projectId: string,
    ): CancelablePromise<void> {
        return this.httpRequest.request({
            method: 'DELETE',
            url: '/api/v1/projects/{project_id}/skills/{skill_id}',
            path: {
                'skill_id': skillId,
                'project_id': projectId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Request Skill Approval
     * Submit skill for approval.
     * @param skillId
     * @param projectId
     * @returns SkillRead Successful Response
     * @throws ApiError
     */
    public requestSkillApprovalApiV1ProjectsProjectIdSkillsSkillIdApprovalPost(
        skillId: string,
        projectId: string,
    ): CancelablePromise<SkillRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/skills/{skill_id}/approval',
            path: {
                'skill_id': skillId,
                'project_id': projectId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Decide Skill Approval
     * Approve/reject/deprecate a skill.
     * @param skillId
     * @param projectId
     * @param requestBody
     * @returns SkillRead Successful Response
     * @throws ApiError
     */
    public decideSkillApprovalApiV1ProjectsProjectIdSkillsSkillIdApprovalDecidePost(
        skillId: string,
        projectId: string,
        requestBody: SkillApprovalRequest,
    ): CancelablePromise<SkillRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/skills/{skill_id}/approval/decide',
            path: {
                'skill_id': skillId,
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
     * Activate Skill
     * Activate a skill (make it available for execution).
     * @param skillId
     * @param projectId
     * @returns SkillRead Successful Response
     * @throws ApiError
     */
    public activateSkillApiV1ProjectsProjectIdSkillsSkillIdActivatePost(
        skillId: string,
        projectId: string,
    ): CancelablePromise<SkillRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/skills/{skill_id}/activate',
            path: {
                'skill_id': skillId,
                'project_id': projectId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Deactivate Skill
     * Deactivate a skill (mark as deprecated).
     * @param skillId
     * @param projectId
     * @param reason
     * @returns SkillRead Successful Response
     * @throws ApiError
     */
    public deactivateSkillApiV1ProjectsProjectIdSkillsSkillIdDeactivatePost(
        skillId: string,
        projectId: string,
        reason: string = 'Deactivated by user',
    ): CancelablePromise<SkillRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/skills/{skill_id}/deactivate',
            path: {
                'skill_id': skillId,
                'project_id': projectId,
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
     * List Active Skills
     * List all active (approved, not deprecated) skills.
     * @param projectId
     * @param category
     * @param page
     * @param pageSize
     * @returns SkillListResponse Successful Response
     * @throws ApiError
     */
    public listActiveSkillsApiV1ProjectsProjectIdSkillsActiveListGet(
        projectId: string,
        category?: (SkillCategory | null),
        page: number = 1,
        pageSize: number = 20,
    ): CancelablePromise<SkillListResponse> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/skills/active/list',
            path: {
                'project_id': projectId,
            },
            query: {
                'category': category,
                'page': page,
                'page_size': pageSize,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * List Registry Skills
     * List all registered skill executors.
     * @param projectId
     * @returns string Successful Response
     * @throws ApiError
     */
    public listRegistrySkillsApiV1ProjectsProjectIdSkillsRegistryListGet(
        projectId: string,
    ): CancelablePromise<Array<string>> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/skills/registry/list',
            path: {
                'project_id': projectId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get Registry Manifest
     * Get manifest for a registered skill.
     * @param skillName
     * @param projectId
     * @returns SkillManifestSchema Successful Response
     * @throws ApiError
     */
    public getRegistryManifestApiV1ProjectsProjectIdSkillsRegistrySkillNameManifestGet(
        skillName: string,
        projectId: string,
    ): CancelablePromise<SkillManifestSchema> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/skills/registry/{skill_name}/manifest',
            path: {
                'skill_name': skillName,
                'project_id': projectId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
}
