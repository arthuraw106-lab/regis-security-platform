/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { OpenAIChatRequest } from '../models/OpenAIChatRequest';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class OpenaiFacadeService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * OpenAI-compatible chat completions
     * OpenAI-compatible chat completions endpoint.
     *
     * Accepts both JWT (Bearer) and API key (Authorization: Bearer regis_xxx) authentication.
     * Uses Gateway with fallback, rate limiting, and refusal detection.
     * @param requestBody
     * @returns any Successful Response
     * @throws ApiError
     */
    public openaiChatCompletionsApiV1V1ChatCompletionsPost(
        requestBody: OpenAIChatRequest,
    ): CancelablePromise<any> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/v1/chat/completions',
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * List available models
     * List all available models across all providers (OpenAI-compatible).
     * @returns any Successful Response
     * @throws ApiError
     */
    public openaiListModelsApiV1V1ModelsGet(): CancelablePromise<any> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/v1/models',
        });
    }
    /**
     * Get model info
     * Get model information (OpenAI-compatible).
     * @param modelId
     * @returns any Successful Response
     * @throws ApiError
     */
    public openaiGetModelApiV1V1ModelsModelIdGet(
        modelId: string,
    ): CancelablePromise<any> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/v1/models/{model_id}',
            path: {
                'model_id': modelId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
}
