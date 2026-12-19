/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ChatCompletionRequest } from '../models/ChatCompletionRequest';
import type { ChatCompletionResponse } from '../models/ChatCompletionResponse';
import type { ModelsResponse } from '../models/ModelsResponse';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class ChatService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * Chat Completion
     * OpenAI-compatible chat completion endpoint.
     * @param requestBody
     * @param authorization
     * @param xApiKey
     * @returns ChatCompletionResponse Successful Response
     * @throws ApiError
     */
    public chatCompletionApiV1ChatCompletionsPost(
        requestBody: ChatCompletionRequest,
        authorization?: (string | null),
        xApiKey?: (string | null),
    ): CancelablePromise<ChatCompletionResponse> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/chat/completions',
            headers: {
                'authorization': authorization,
                'X-API-Key': xApiKey,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Chat Completion Stream
     * OpenAI-compatible streaming chat completion endpoint.
     * @param requestBody
     * @param authorization
     * @param xApiKey
     * @returns any Successful Response
     * @throws ApiError
     */
    public chatCompletionStreamApiV1ChatCompletionsStreamPost(
        requestBody: ChatCompletionRequest,
        authorization?: (string | null),
        xApiKey?: (string | null),
    ): CancelablePromise<any> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/chat/completions/stream',
            headers: {
                'authorization': authorization,
                'X-API-Key': xApiKey,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * List Models
     * List available models across all providers.
     * @param authorization
     * @param xApiKey
     * @returns ModelsResponse Successful Response
     * @throws ApiError
     */
    public listModelsApiV1ChatModelsGet(
        authorization?: (string | null),
        xApiKey?: (string | null),
    ): CancelablePromise<ModelsResponse> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/chat/models',
            headers: {
                'authorization': authorization,
                'X-API-Key': xApiKey,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
}
