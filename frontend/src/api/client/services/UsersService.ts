/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { PaginatedResponse_UserRead_ } from '../models/PaginatedResponse_UserRead_';
import type { UserRead } from '../models/UserRead';
import type { UserUpdate } from '../models/UserUpdate';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class UsersService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * List Users
     * List users (superuser only).
     * @param page
     * @param pageSize
     * @returns PaginatedResponse_UserRead_ Successful Response
     * @throws ApiError
     */
    public listUsersApiV1UsersGet(
        page: number = 1,
        pageSize: number = 20,
    ): CancelablePromise<PaginatedResponse_UserRead_> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/users',
            query: {
                'page': page,
                'page_size': pageSize,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get User
     * Get user by ID (superuser or self).
     * @param userId
     * @returns UserRead Successful Response
     * @throws ApiError
     */
    public getUserApiV1UsersUserIdGet(
        userId: string,
    ): CancelablePromise<UserRead> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/users/{user_id}',
            path: {
                'user_id': userId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Update User
     * Update user (superuser or self for limited fields).
     * @param userId
     * @param requestBody
     * @returns UserRead Successful Response
     * @throws ApiError
     */
    public updateUserApiV1UsersUserIdPatch(
        userId: string,
        requestBody: UserUpdate,
    ): CancelablePromise<UserRead> {
        return this.httpRequest.request({
            method: 'PATCH',
            url: '/api/v1/users/{user_id}',
            path: {
                'user_id': userId,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Delete User
     * Delete user (superuser only).
     * @param userId
     * @returns void
     * @throws ApiError
     */
    public deleteUserApiV1UsersUserIdDelete(
        userId: string,
    ): CancelablePromise<void> {
        return this.httpRequest.request({
            method: 'DELETE',
            url: '/api/v1/users/{user_id}',
            path: {
                'user_id': userId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
}
