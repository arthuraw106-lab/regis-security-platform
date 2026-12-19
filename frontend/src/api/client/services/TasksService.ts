/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { AttemptRead } from '../models/AttemptRead';
import type { ExecutionEventRead } from '../models/ExecutionEventRead';
import type { PaginatedResponse_TaskRead_ } from '../models/PaginatedResponse_TaskRead_';
import type { PaginatedResponse_TaskRunRead_ } from '../models/PaginatedResponse_TaskRunRead_';
import type { PlanNodeRead } from '../models/PlanNodeRead';
import type { TaskCreate } from '../models/TaskCreate';
import type { TaskRead } from '../models/TaskRead';
import type { TaskRunApprovalRequest } from '../models/TaskRunApprovalRequest';
import type { TaskRunCreate } from '../models/TaskRunCreate';
import type { TaskRunRead } from '../models/TaskRunRead';
import type { TaskRunStatus } from '../models/TaskRunStatus';
import type { TaskStatus } from '../models/TaskStatus';
import type { TaskUpdate } from '../models/TaskUpdate';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class TasksService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * Create Task
     * Create a new task definition.
     * @param projectId
     * @param requestBody
     * @returns TaskRead Successful Response
     * @throws ApiError
     */
    public createTaskApiV1ProjectsProjectIdTasksPost(
        projectId: string,
        requestBody: TaskCreate,
    ): CancelablePromise<TaskRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/tasks',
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
     * List Tasks
     * List tasks in a project.
     * @param projectId
     * @param page
     * @param pageSize
     * @param status
     * @returns PaginatedResponse_TaskRead_ Successful Response
     * @throws ApiError
     */
    public listTasksApiV1ProjectsProjectIdTasksGet(
        projectId: string,
        page: number = 1,
        pageSize: number = 20,
        status?: (TaskStatus | null),
    ): CancelablePromise<PaginatedResponse_TaskRead_> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/tasks',
            path: {
                'project_id': projectId,
            },
            query: {
                'page': page,
                'page_size': pageSize,
                'status': status,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Create Task Run
     * Create and start a task run.
     * @param taskId
     * @param projectId
     * @param requestBody
     * @returns TaskRunRead Successful Response
     * @throws ApiError
     */
    public createTaskRunApiV1ProjectsProjectIdTasksTaskIdRunsPost(
        taskId: string,
        projectId: string,
        requestBody: TaskRunCreate,
    ): CancelablePromise<TaskRunRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/tasks/{task_id}/runs',
            path: {
                'task_id': taskId,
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
     * List Task Runs
     * List task runs in a project.
     * @param projectId
     * @param page
     * @param pageSize
     * @param taskId
     * @param status
     * @returns PaginatedResponse_TaskRunRead_ Successful Response
     * @throws ApiError
     */
    public listTaskRunsApiV1ProjectsProjectIdTasksRunsGet(
        projectId: string,
        page: number = 1,
        pageSize: number = 20,
        taskId?: (string | null),
        status?: (TaskRunStatus | null),
    ): CancelablePromise<PaginatedResponse_TaskRunRead_> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/tasks/runs',
            path: {
                'project_id': projectId,
            },
            query: {
                'page': page,
                'page_size': pageSize,
                'task_id': taskId,
                'status': status,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get Task Run
     * Get a task run by ID.
     * @param runId
     * @param projectId
     * @returns TaskRunRead Successful Response
     * @throws ApiError
     */
    public getTaskRunApiV1ProjectsProjectIdTasksRunsRunIdGet(
        runId: string,
        projectId: string,
    ): CancelablePromise<TaskRunRead> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/tasks/runs/{run_id}',
            path: {
                'run_id': runId,
                'project_id': projectId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get Task Run Nodes
     * Get all nodes for a task run.
     * @param runId
     * @param projectId
     * @returns PlanNodeRead Successful Response
     * @throws ApiError
     */
    public getTaskRunNodesApiV1ProjectsProjectIdTasksRunsRunIdNodesGet(
        runId: string,
        projectId: string,
    ): CancelablePromise<Array<PlanNodeRead>> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/tasks/runs/{run_id}/nodes',
            path: {
                'run_id': runId,
                'project_id': projectId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get Plan Node
     * Get a specific plan node.
     * @param runId
     * @param nodeId
     * @param projectId
     * @returns PlanNodeRead Successful Response
     * @throws ApiError
     */
    public getPlanNodeApiV1ProjectsProjectIdTasksRunsRunIdNodesNodeIdGet(
        runId: string,
        nodeId: string,
        projectId: string,
    ): CancelablePromise<PlanNodeRead> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/tasks/runs/{run_id}/nodes/{node_id}',
            path: {
                'run_id': runId,
                'node_id': nodeId,
                'project_id': projectId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get Node Attempts
     * Get all attempts for a node.
     * @param runId
     * @param nodeId
     * @param projectId
     * @returns AttemptRead Successful Response
     * @throws ApiError
     */
    public getNodeAttemptsApiV1ProjectsProjectIdTasksRunsRunIdNodesNodeIdAttemptsGet(
        runId: string,
        nodeId: string,
        projectId: string,
    ): CancelablePromise<Array<AttemptRead>> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/tasks/runs/{run_id}/nodes/{node_id}/attempts',
            path: {
                'run_id': runId,
                'node_id': nodeId,
                'project_id': projectId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get Task Run Events
     * Get execution events for a task run.
     * @param runId
     * @param projectId
     * @param limit
     * @param offset
     * @returns ExecutionEventRead Successful Response
     * @throws ApiError
     */
    public getTaskRunEventsApiV1ProjectsProjectIdTasksRunsRunIdEventsGet(
        runId: string,
        projectId: string,
        limit: number = 100,
        offset?: number,
    ): CancelablePromise<Array<ExecutionEventRead>> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/tasks/runs/{run_id}/events',
            path: {
                'run_id': runId,
                'project_id': projectId,
            },
            query: {
                'limit': limit,
                'offset': offset,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Cancel Task Run
     * Cancel a running task run.
     * @param runId
     * @param projectId
     * @returns TaskRunRead Successful Response
     * @throws ApiError
     */
    public cancelTaskRunApiV1ProjectsProjectIdTasksRunsRunIdCancelPost(
        runId: string,
        projectId: string,
    ): CancelablePromise<TaskRunRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/tasks/runs/{run_id}/cancel',
            path: {
                'run_id': runId,
                'project_id': projectId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Pause Task Run
     * Pause a running task run.
     * @param runId
     * @param projectId
     * @returns TaskRunRead Successful Response
     * @throws ApiError
     */
    public pauseTaskRunApiV1ProjectsProjectIdTasksRunsRunIdPausePost(
        runId: string,
        projectId: string,
    ): CancelablePromise<TaskRunRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/tasks/runs/{run_id}/pause',
            path: {
                'run_id': runId,
                'project_id': projectId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Resume Task Run
     * Resume a paused task run.
     * @param runId
     * @param projectId
     * @returns TaskRunRead Successful Response
     * @throws ApiError
     */
    public resumeTaskRunApiV1ProjectsProjectIdTasksRunsRunIdResumePost(
        runId: string,
        projectId: string,
    ): CancelablePromise<TaskRunRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/tasks/runs/{run_id}/resume',
            path: {
                'run_id': runId,
                'project_id': projectId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Approve Task Run
     * Approve a task run waiting for approval (requires project admin/owner).
     * @param runId
     * @param projectId
     * @param requestBody
     * @returns TaskRunRead Successful Response
     * @throws ApiError
     */
    public approveTaskRunApiV1ProjectsProjectIdTasksRunsRunIdApprovePost(
        runId: string,
        projectId: string,
        requestBody?: (TaskRunApprovalRequest | null),
    ): CancelablePromise<TaskRunRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/tasks/runs/{run_id}/approve',
            path: {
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
     * Reject Task Run
     * Reject a task run waiting for approval (requires project admin/owner).
     * @param runId
     * @param projectId
     * @param requestBody
     * @returns TaskRunRead Successful Response
     * @throws ApiError
     */
    public rejectTaskRunApiV1ProjectsProjectIdTasksRunsRunIdRejectPost(
        runId: string,
        projectId: string,
        requestBody: TaskRunApprovalRequest,
    ): CancelablePromise<TaskRunRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/tasks/runs/{run_id}/reject',
            path: {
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
     * Get Task
     * Get a task by ID.
     * @param taskId
     * @param projectId
     * @returns TaskRead Successful Response
     * @throws ApiError
     */
    public getTaskApiV1ProjectsProjectIdTasksTaskIdGet(
        taskId: string,
        projectId: string,
    ): CancelablePromise<TaskRead> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/tasks/{task_id}',
            path: {
                'task_id': taskId,
                'project_id': projectId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Update Task
     * Update a task (only DRAFT tasks can be modified).
     * @param taskId
     * @param projectId
     * @param requestBody
     * @returns TaskRead Successful Response
     * @throws ApiError
     */
    public updateTaskApiV1ProjectsProjectIdTasksTaskIdPatch(
        taskId: string,
        projectId: string,
        requestBody: TaskUpdate,
    ): CancelablePromise<TaskRead> {
        return this.httpRequest.request({
            method: 'PATCH',
            url: '/api/v1/projects/{project_id}/tasks/{task_id}',
            path: {
                'task_id': taskId,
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
     * Delete Task
     * Delete a task (only DRAFT tasks).
     * @param taskId
     * @param projectId
     * @returns void
     * @throws ApiError
     */
    public deleteTaskApiV1ProjectsProjectIdTasksTaskIdDelete(
        taskId: string,
        projectId: string,
    ): CancelablePromise<void> {
        return this.httpRequest.request({
            method: 'DELETE',
            url: '/api/v1/projects/{project_id}/tasks/{task_id}',
            path: {
                'task_id': taskId,
                'project_id': projectId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
}
