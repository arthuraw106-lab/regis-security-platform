/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { AgentRead } from '../models/AgentRead';
import type { AgentRunListItem } from '../models/AgentRunListItem';
import type { AgentRunRead } from '../models/AgentRunRead';
import type { AgentRunStatus } from '../models/AgentRunStatus';
import type { AgentStatus } from '../models/AgentStatus';
import type { AgentVersionRead } from '../models/AgentVersionRead';
import type { AgentVersionStatus } from '../models/AgentVersionStatus';
import type { Body_approve_agent_version_api_v1_projects__project_id__agents__agent_id__versions__version_id__approve_post } from '../models/Body_approve_agent_version_api_v1_projects__project_id__agents__agent_id__versions__version_id__approve_post';
import type { Body_create_agent_api_v1_projects__project_id__agents_post } from '../models/Body_create_agent_api_v1_projects__project_id__agents_post';
import type { Body_create_agent_run_api_v1_projects__project_id__agents__agent_id__runs_post } from '../models/Body_create_agent_run_api_v1_projects__project_id__agents__agent_id__runs_post';
import type { Body_create_agent_version_api_v1_projects__project_id__agents__agent_id__versions_post } from '../models/Body_create_agent_version_api_v1_projects__project_id__agents__agent_id__versions_post';
import type { Body_retire_agent_version_api_v1_projects__project_id__agents__agent_id__versions__version_id__retire_post } from '../models/Body_retire_agent_version_api_v1_projects__project_id__agents__agent_id__versions__version_id__retire_post';
import type { Body_update_agent_api_v1_projects__project_id__agents__agent_id__patch } from '../models/Body_update_agent_api_v1_projects__project_id__agents__agent_id__patch';
import type { Body_validate_agent_version_api_v1_projects__project_id__agents__agent_id__versions__version_id__validate_post } from '../models/Body_validate_agent_version_api_v1_projects__project_id__agents__agent_id__versions__version_id__validate_post';
import type { UserRead } from '../models/UserRead';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class AgentsService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * List Agents
     * List agents in the current project.
     * @param projectId
     * @param requestBody
     * @param status
     * @param limit
     * @param offset
     * @returns AgentRead Successful Response
     * @throws ApiError
     */
    public listAgentsApiV1ProjectsProjectIdAgentsGet(
        projectId: string,
        requestBody: UserRead,
        status?: (AgentStatus | null),
        limit: number = 50,
        offset?: number,
    ): CancelablePromise<Array<AgentRead>> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/agents',
            path: {
                'project_id': projectId,
            },
            query: {
                'status': status,
                'limit': limit,
                'offset': offset,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Create Agent
     * Create a new agent definition.
     * @param projectId
     * @param requestBody
     * @returns AgentRead Successful Response
     * @throws ApiError
     */
    public createAgentApiV1ProjectsProjectIdAgentsPost(
        projectId: string,
        requestBody: Body_create_agent_api_v1_projects__project_id__agents_post,
    ): CancelablePromise<AgentRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/agents',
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
     * Get Agent
     * Get agent definition with current version info.
     * @param agentId
     * @param projectId
     * @param requestBody
     * @returns AgentRead Successful Response
     * @throws ApiError
     */
    public getAgentApiV1ProjectsProjectIdAgentsAgentIdGet(
        agentId: string,
        projectId: string,
        requestBody: UserRead,
    ): CancelablePromise<AgentRead> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/agents/{agent_id}',
            path: {
                'agent_id': agentId,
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
     * Update Agent
     * Update agent definition.
     * @param agentId
     * @param projectId
     * @param requestBody
     * @returns AgentRead Successful Response
     * @throws ApiError
     */
    public updateAgentApiV1ProjectsProjectIdAgentsAgentIdPatch(
        agentId: string,
        projectId: string,
        requestBody: Body_update_agent_api_v1_projects__project_id__agents__agent_id__patch,
    ): CancelablePromise<AgentRead> {
        return this.httpRequest.request({
            method: 'PATCH',
            url: '/api/v1/projects/{project_id}/agents/{agent_id}',
            path: {
                'agent_id': agentId,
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
     * Delete Agent
     * Delete an agent (only if no approved versions exist).
     * @param agentId
     * @param projectId
     * @param requestBody
     * @returns void
     * @throws ApiError
     */
    public deleteAgentApiV1ProjectsProjectIdAgentsAgentIdDelete(
        agentId: string,
        projectId: string,
        requestBody: UserRead,
    ): CancelablePromise<void> {
        return this.httpRequest.request({
            method: 'DELETE',
            url: '/api/v1/projects/{project_id}/agents/{agent_id}',
            path: {
                'agent_id': agentId,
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
     * List Agent Versions
     * List versions of an agent.
     * @param agentId
     * @param projectId
     * @param requestBody
     * @param status
     * @param limit
     * @param offset
     * @returns AgentVersionRead Successful Response
     * @throws ApiError
     */
    public listAgentVersionsApiV1ProjectsProjectIdAgentsAgentIdVersionsGet(
        agentId: string,
        projectId: string,
        requestBody: UserRead,
        status?: (AgentVersionStatus | null),
        limit: number = 50,
        offset?: number,
    ): CancelablePromise<Array<AgentVersionRead>> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/agents/{agent_id}/versions',
            path: {
                'agent_id': agentId,
                'project_id': projectId,
            },
            query: {
                'status': status,
                'limit': limit,
                'offset': offset,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Create Agent Version
     * Create a new draft version of an agent.
     * @param agentId
     * @param projectId
     * @param requestBody
     * @returns AgentVersionRead Successful Response
     * @throws ApiError
     */
    public createAgentVersionApiV1ProjectsProjectIdAgentsAgentIdVersionsPost(
        agentId: string,
        projectId: string,
        requestBody: Body_create_agent_version_api_v1_projects__project_id__agents__agent_id__versions_post,
    ): CancelablePromise<AgentVersionRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/agents/{agent_id}/versions',
            path: {
                'agent_id': agentId,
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
     * Get Agent Version
     * Get a specific agent version.
     * @param agentId
     * @param versionId
     * @param projectId
     * @param requestBody
     * @returns AgentVersionRead Successful Response
     * @throws ApiError
     */
    public getAgentVersionApiV1ProjectsProjectIdAgentsAgentIdVersionsVersionIdGet(
        agentId: string,
        versionId: string,
        projectId: string,
        requestBody: UserRead,
    ): CancelablePromise<AgentVersionRead> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/agents/{agent_id}/versions/{version_id}',
            path: {
                'agent_id': agentId,
                'version_id': versionId,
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
     * Validate Agent Version
     * Validate an agent version (schemas, tool refs, model capabilities).
     * @param agentId
     * @param versionId
     * @param projectId
     * @param requestBody
     * @returns AgentVersionRead Successful Response
     * @throws ApiError
     */
    public validateAgentVersionApiV1ProjectsProjectIdAgentsAgentIdVersionsVersionIdValidatePost(
        agentId: string,
        versionId: string,
        projectId: string,
        requestBody: Body_validate_agent_version_api_v1_projects__project_id__agents__agent_id__versions__version_id__validate_post,
    ): CancelablePromise<AgentVersionRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/agents/{agent_id}/versions/{version_id}/validate',
            path: {
                'agent_id': agentId,
                'version_id': versionId,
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
     * Approve Agent Version
     * Approve an agent version (makes it immutable).
     * @param agentId
     * @param versionId
     * @param projectId
     * @param requestBody
     * @returns AgentVersionRead Successful Response
     * @throws ApiError
     */
    public approveAgentVersionApiV1ProjectsProjectIdAgentsAgentIdVersionsVersionIdApprovePost(
        agentId: string,
        versionId: string,
        projectId: string,
        requestBody: Body_approve_agent_version_api_v1_projects__project_id__agents__agent_id__versions__version_id__approve_post,
    ): CancelablePromise<AgentVersionRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/agents/{agent_id}/versions/{version_id}/approve',
            path: {
                'agent_id': agentId,
                'version_id': versionId,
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
     * Retire Agent Version
     * Retire an agent version.
     * @param agentId
     * @param versionId
     * @param projectId
     * @param requestBody
     * @returns AgentVersionRead Successful Response
     * @throws ApiError
     */
    public retireAgentVersionApiV1ProjectsProjectIdAgentsAgentIdVersionsVersionIdRetirePost(
        agentId: string,
        versionId: string,
        projectId: string,
        requestBody: Body_retire_agent_version_api_v1_projects__project_id__agents__agent_id__versions__version_id__retire_post,
    ): CancelablePromise<AgentVersionRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/agents/{agent_id}/versions/{version_id}/retire',
            path: {
                'agent_id': agentId,
                'version_id': versionId,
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
     * Create Agent Run
     * Create and start a new agent run.
     * @param agentId
     * @param projectId
     * @param requestBody
     * @returns AgentRunRead Successful Response
     * @throws ApiError
     */
    public createAgentRunApiV1ProjectsProjectIdAgentsAgentIdRunsPost(
        agentId: string,
        projectId: string,
        requestBody: Body_create_agent_run_api_v1_projects__project_id__agents__agent_id__runs_post,
    ): CancelablePromise<AgentRunRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/agents/{agent_id}/runs',
            path: {
                'agent_id': agentId,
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
     * List Agent Runs
     * List runs for an agent.
     * @param agentId
     * @param projectId
     * @param requestBody
     * @param status
     * @param limit
     * @param offset
     * @returns AgentRunListItem Successful Response
     * @throws ApiError
     */
    public listAgentRunsApiV1ProjectsProjectIdAgentsAgentIdRunsGet(
        agentId: string,
        projectId: string,
        requestBody: UserRead,
        status?: (AgentRunStatus | null),
        limit: number = 50,
        offset?: number,
    ): CancelablePromise<Array<AgentRunListItem>> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/agents/{agent_id}/runs',
            path: {
                'agent_id': agentId,
                'project_id': projectId,
            },
            query: {
                'status': status,
                'limit': limit,
                'offset': offset,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get Agent Run
     * Get a specific agent run.
     * @param agentId
     * @param runId
     * @param projectId
     * @param requestBody
     * @returns AgentRunRead Successful Response
     * @throws ApiError
     */
    public getAgentRunApiV1ProjectsProjectIdAgentsAgentIdRunsRunIdGet(
        agentId: string,
        runId: string,
        projectId: string,
        requestBody: UserRead,
    ): CancelablePromise<AgentRunRead> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/agents/{agent_id}/runs/{run_id}',
            path: {
                'agent_id': agentId,
                'run_id': runId,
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
     * Cancel Agent Run
     * Cancel a running agent run.
     * @param agentId
     * @param runId
     * @param projectId
     * @param requestBody
     * @returns AgentRunRead Successful Response
     * @throws ApiError
     */
    public cancelAgentRunApiV1ProjectsProjectIdAgentsAgentIdRunsRunIdCancelPost(
        agentId: string,
        runId: string,
        projectId: string,
        requestBody: UserRead,
    ): CancelablePromise<AgentRunRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/agents/{agent_id}/runs/{run_id}/cancel',
            path: {
                'agent_id': agentId,
                'run_id': runId,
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
