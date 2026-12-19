/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
export type HealthResponse = {
    status: HealthResponse.status;
    version: string;
    database: HealthResponse.database;
    redis: HealthResponse.redis;
};
export namespace HealthResponse {
    export enum status {
        HEALTHY = 'healthy',
        DEGRADED = 'degraded',
        UNHEALTHY = 'unhealthy',
    }
    export enum database {
        CONNECTED = 'connected',
        DISCONNECTED = 'disconnected',
    }
    export enum redis {
        CONNECTED = 'connected',
        DISCONNECTED = 'disconnected',
    }
}

