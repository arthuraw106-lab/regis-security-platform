/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class EventsService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * List Events
     * List execution events for a project (REST polling fallback).
     *
     * Supports filtering by task_run_id and event_type.
     * @param projectId
     * @param taskRunId Filter by task run ID
     * @param eventType Filter by event type
     * @param limit
     * @param offset
     * @returns any Successful Response
     * @throws ApiError
     */
    public listEventsApiV1ProjectsProjectIdEventsGet(
        projectId: string,
        taskRunId?: (string | null),
        eventType?: (string | null),
        limit: number = 100,
        offset?: number,
    ): CancelablePromise<Record<string, any>> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/events',
            path: {
                'project_id': projectId,
            },
            query: {
                'task_run_id': taskRunId,
                'event_type': eventType,
                'limit': limit,
                'offset': offset,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Replay Events
     * Replay all events for a specific task run (for reconnection/sync).
     *
     * Returns events in chronological order.
     * @param projectId
     * @param taskRunId Task run ID to replay
     * @param limit
     * @returns any Successful Response
     * @throws ApiError
     */
    public replayEventsApiV1ProjectsProjectIdEventsReplayGet(
        projectId: string,
        taskRunId: string,
        limit: number = 200,
    ): CancelablePromise<Record<string, any>> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/events/replay',
            path: {
                'project_id': projectId,
            },
            query: {
                'task_run_id': taskRunId,
                'limit': limit,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get Task Run Events
     * Get events for a specific task run (REST endpoint).
     * @param runId
     * @param projectId
     * @param limit
     * @returns any Successful Response
     * @throws ApiError
     */
    public getTaskRunEventsApiV1ProjectsProjectIdTaskRunsRunIdEventsGet(
        runId: string,
        projectId: string,
        limit: number = 100,
    ): CancelablePromise<Record<string, any>> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/task-runs/{run_id}/events',
            path: {
                'run_id': runId,
                'project_id': projectId,
            },
            query: {
                'limit': limit,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
}
