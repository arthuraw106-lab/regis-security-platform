/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { LoginRequest } from '../models/LoginRequest';
import type { MFADisableRequest } from '../models/MFADisableRequest';
import type { MFAEnableRequest } from '../models/MFAEnableRequest';
import type { MFASetupResponse } from '../models/MFASetupResponse';
import type { MFAStatusResponse } from '../models/MFAStatusResponse';
import type { MFAVerifyRequest } from '../models/MFAVerifyRequest';
import type { RefreshRequest } from '../models/RefreshRequest';
import type { SessionRead } from '../models/SessionRead';
import type { SessionRevokeAllRequest } from '../models/SessionRevokeAllRequest';
import type { TokenResponse } from '../models/TokenResponse';
import type { UserCreate } from '../models/UserCreate';
import type { UserRead } from '../models/UserRead';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class AuthService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * Register
     * Register a new user.
     * @param requestBody
     * @returns UserRead Successful Response
     * @throws ApiError
     */
    public registerApiV1AuthRegisterPost(
        requestBody: UserCreate,
    ): CancelablePromise<UserRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/auth/register',
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Login
     * Login with email and password.
     * @param requestBody
     * @returns TokenResponse Successful Response
     * @throws ApiError
     */
    public loginApiV1AuthLoginPost(
        requestBody: LoginRequest,
    ): CancelablePromise<TokenResponse> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/auth/login',
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Refresh Token
     * Refresh access token using refresh token.
     * @param requestBody
     * @returns TokenResponse Successful Response
     * @throws ApiError
     */
    public refreshTokenApiV1AuthRefreshPost(
        requestBody: RefreshRequest,
    ): CancelablePromise<TokenResponse> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/auth/refresh',
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get Current User Info
     * Get current user profile.
     * @returns UserRead Successful Response
     * @throws ApiError
     */
    public getCurrentUserInfoApiV1AuthMeGet(): CancelablePromise<UserRead> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/auth/me',
        });
    }
    /**
     * Get Mfa Status
     * Get current MFA status for the authenticated user.
     * @returns MFAStatusResponse Successful Response
     * @throws ApiError
     */
    public getMfaStatusApiV1AuthMfaStatusGet(): CancelablePromise<MFAStatusResponse> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/auth/mfa/status',
        });
    }
    /**
     * Setup Mfa
     * Initiate MFA setup - generates secret and QR code.
     * @returns MFASetupResponse Successful Response
     * @throws ApiError
     */
    public setupMfaApiV1AuthMfaSetupPost(): CancelablePromise<MFASetupResponse> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/auth/mfa/setup',
        });
    }
    /**
     * Verify Mfa Code
     * Verify a TOTP code without enabling MFA.
     * @param requestBody
     * @returns any Successful Response
     * @throws ApiError
     */
    public verifyMfaCodeApiV1AuthMfaVerifyPost(
        requestBody: MFAVerifyRequest,
    ): CancelablePromise<Record<string, any>> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/auth/mfa/verify',
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Enable Mfa
     * Enable MFA after verifying the TOTP code.
     * @param requestBody
     * @returns MFAStatusResponse Successful Response
     * @throws ApiError
     */
    public enableMfaApiV1AuthMfaEnablePost(
        requestBody: MFAEnableRequest,
    ): CancelablePromise<MFAStatusResponse> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/auth/mfa/enable',
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Disable Mfa
     * Disable MFA - requires password and optionally TOTP code.
     * @param requestBody
     * @returns MFAStatusResponse Successful Response
     * @throws ApiError
     */
    public disableMfaApiV1AuthMfaDisablePost(
        requestBody: MFADisableRequest,
    ): CancelablePromise<MFAStatusResponse> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/auth/mfa/disable',
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * List Sessions
     * List all active sessions for the current user.
     * @returns SessionRead Successful Response
     * @throws ApiError
     */
    public listSessionsApiV1AuthSessionsGet(): CancelablePromise<Array<SessionRead>> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/auth/sessions',
        });
    }
    /**
     * Revoke All Sessions
     * Revoke all sessions for the current user (optionally excluding current).
     * @param requestBody
     * @returns any Successful Response
     * @throws ApiError
     */
    public revokeAllSessionsApiV1AuthSessionsDelete(
        requestBody: SessionRevokeAllRequest,
    ): CancelablePromise<Record<string, any>> {
        return this.httpRequest.request({
            method: 'DELETE',
            url: '/api/v1/auth/sessions',
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Revoke Session
     * Revoke a specific session.
     * @param sessionId
     * @returns any Successful Response
     * @throws ApiError
     */
    public revokeSessionApiV1AuthSessionsSessionIdDelete(
        sessionId: string,
    ): CancelablePromise<Record<string, any>> {
        return this.httpRequest.request({
            method: 'DELETE',
            url: '/api/v1/auth/sessions/{session_id}',
            path: {
                'session_id': sessionId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
}
