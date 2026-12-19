/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { HealthResponse } from '../models/HealthResponse';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class HealthService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * Health Check
     * Health check endpoint.
     * @returns HealthResponse Successful Response
     * @throws ApiError
     */
    public healthCheckApiV1HealthGet(): CancelablePromise<HealthResponse> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/health',
        });
    }
    /**
     * Readiness Check
     * Readiness check for Kubernetes.
     * @returns string Successful Response
     * @throws ApiError
     */
    public readinessCheckApiV1HealthReadyGet(): CancelablePromise<Record<string, string>> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/health/ready',
        });
    }
    /**
     * Liveness Check
     * Liveness check for Kubernetes.
     * @returns string Successful Response
     * @throws ApiError
     */
    public livenessCheckApiV1HealthLiveGet(): CancelablePromise<Record<string, string>> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/health/live',
        });
    }
}
