/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { IssueTokenRequest } from '../models/IssueTokenRequest';
import type { IssueTokenResponse } from '../models/IssueTokenResponse';
import type { RevokeTokenRequest } from '../models/RevokeTokenRequest';
import type { RevokeTokenResponse } from '../models/RevokeTokenResponse';
import type { ValidateTokenRequest } from '../models/ValidateTokenRequest';
import type { ValidateTokenResponse } from '../models/ValidateTokenResponse';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class AttemptTokensService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * Issue an attempt-scoped token
     * Issues a short-lived JWT token for a specific task attempt. Token can be used for Gateway and/or MCP access.
     * @param requestBody
     * @param authorization
     * @param xApiKey
     * @returns IssueTokenResponse Successful Response
     * @throws ApiError
     */
    public issueAttemptTokenApiV1ProjectsProjectIdAttemptTokensIssuePost(
        requestBody: IssueTokenRequest,
        authorization?: (string | null),
        xApiKey?: (string | null),
    ): CancelablePromise<IssueTokenResponse> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/attempt-tokens/issue',
            headers: {
                'Authorization': authorization,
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
     * Issue an attempt-scoped token
     * Issues a short-lived JWT token for a specific task attempt. Token can be used for Gateway and/or MCP access.
     * @param requestBody
     * @param authorization
     * @param xApiKey
     * @returns IssueTokenResponse Successful Response
     * @throws ApiError
     */
    public issueAttemptTokenApiV1ProjectsProjectIdAttemptTokensIssuePost1(
        requestBody: IssueTokenRequest,
        authorization?: (string | null),
        xApiKey?: (string | null),
    ): CancelablePromise<IssueTokenResponse> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/attempt-tokens/issue',
            headers: {
                'Authorization': authorization,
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
     * Validate an attempt token
     * Validates an attempt token and returns its payload if valid.
     * @param requestBody
     * @returns ValidateTokenResponse Successful Response
     * @throws ApiError
     */
    public validateAttemptTokenApiV1ProjectsProjectIdAttemptTokensValidatePost(
        requestBody: ValidateTokenRequest,
    ): CancelablePromise<ValidateTokenResponse> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/attempt-tokens/validate',
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Validate an attempt token
     * Validates an attempt token and returns its payload if valid.
     * @param requestBody
     * @returns ValidateTokenResponse Successful Response
     * @throws ApiError
     */
    public validateAttemptTokenApiV1ProjectsProjectIdAttemptTokensValidatePost1(
        requestBody: ValidateTokenRequest,
    ): CancelablePromise<ValidateTokenResponse> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/attempt-tokens/validate',
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Revoke an attempt token
     * Revokes an attempt token (adds to denylist). Note: requires Redis for production use.
     * @param requestBody
     * @returns RevokeTokenResponse Successful Response
     * @throws ApiError
     */
    public revokeAttemptTokenApiV1ProjectsProjectIdAttemptTokensRevokePost(
        requestBody: RevokeTokenRequest,
    ): CancelablePromise<RevokeTokenResponse> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/attempt-tokens/revoke',
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Revoke an attempt token
     * Revokes an attempt token (adds to denylist). Note: requires Redis for production use.
     * @param requestBody
     * @returns RevokeTokenResponse Successful Response
     * @throws ApiError
     */
    public revokeAttemptTokenApiV1ProjectsProjectIdAttemptTokensRevokePost1(
        requestBody: RevokeTokenRequest,
    ): CancelablePromise<RevokeTokenResponse> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/attempt-tokens/revoke',
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
}
