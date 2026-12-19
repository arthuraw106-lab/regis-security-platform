/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { Body_create_webhook_api_v1_projects__project_id__webhooks_post } from '../models/Body_create_webhook_api_v1_projects__project_id__webhooks_post';
import type { Body_update_webhook_api_v1_projects__project_id__webhooks__webhook_id__patch } from '../models/Body_update_webhook_api_v1_projects__project_id__webhooks__webhook_id__patch';
import type { UserRead } from '../models/UserRead';
import type { WebhookRead } from '../models/WebhookRead';
import type { WebhookReadWithSecret } from '../models/WebhookReadWithSecret';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class WebhooksService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * Create webhook
     * Create a new webhook for the project.
     * @param projectId
     * @param requestBody
     * @returns WebhookReadWithSecret Successful Response
     * @throws ApiError
     */
    public createWebhookApiV1ProjectsProjectIdWebhooksPost(
        projectId: string,
        requestBody: Body_create_webhook_api_v1_projects__project_id__webhooks_post,
    ): CancelablePromise<WebhookReadWithSecret> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/webhooks',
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
     * List webhooks
     * List all webhooks for the project.
     * @param projectId
     * @param requestBody
     * @param activeOnly Filter to active webhooks only
     * @returns WebhookRead Successful Response
     * @throws ApiError
     */
    public listWebhooksApiV1ProjectsProjectIdWebhooksGet(
        projectId: string,
        requestBody: UserRead,
        activeOnly: boolean = true,
    ): CancelablePromise<Array<WebhookRead>> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/webhooks',
            path: {
                'project_id': projectId,
            },
            query: {
                'active_only': activeOnly,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get webhook
     * Get a webhook by ID (includes secret for owners).
     * @param projectId
     * @param webhookId
     * @param requestBody
     * @returns WebhookReadWithSecret Successful Response
     * @throws ApiError
     */
    public getWebhookApiV1ProjectsProjectIdWebhooksWebhookIdGet(
        projectId: string,
        webhookId: string,
        requestBody: UserRead,
    ): CancelablePromise<WebhookReadWithSecret> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/webhooks/{webhook_id}',
            path: {
                'project_id': projectId,
                'webhook_id': webhookId,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Update webhook
     * Update a webhook.
     * @param projectId
     * @param webhookId
     * @param requestBody
     * @returns WebhookReadWithSecret Successful Response
     * @throws ApiError
     */
    public updateWebhookApiV1ProjectsProjectIdWebhooksWebhookIdPatch(
        projectId: string,
        webhookId: string,
        requestBody: Body_update_webhook_api_v1_projects__project_id__webhooks__webhook_id__patch,
    ): CancelablePromise<WebhookReadWithSecret> {
        return this.httpRequest.request({
            method: 'PATCH',
            url: '/api/v1/projects/{project_id}/webhooks/{webhook_id}',
            path: {
                'project_id': projectId,
                'webhook_id': webhookId,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Delete webhook
     * Delete a webhook.
     * @param projectId
     * @param webhookId
     * @param requestBody
     * @returns void
     * @throws ApiError
     */
    public deleteWebhookApiV1ProjectsProjectIdWebhooksWebhookIdDelete(
        projectId: string,
        webhookId: string,
        requestBody: UserRead,
    ): CancelablePromise<void> {
        return this.httpRequest.request({
            method: 'DELETE',
            url: '/api/v1/projects/{project_id}/webhooks/{webhook_id}',
            path: {
                'project_id': projectId,
                'webhook_id': webhookId,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Test webhook delivery
     * Send a test payload to the webhook.
     * @param projectId
     * @param webhookId
     * @param requestBody
     * @returns string Successful Response
     * @throws ApiError
     */
    public testWebhookApiV1ProjectsProjectIdWebhooksWebhookIdTestPost(
        projectId: string,
        webhookId: string,
        requestBody: UserRead,
    ): CancelablePromise<Record<string, string>> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/webhooks/{webhook_id}/test',
            path: {
                'project_id': projectId,
                'webhook_id': webhookId,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
}
