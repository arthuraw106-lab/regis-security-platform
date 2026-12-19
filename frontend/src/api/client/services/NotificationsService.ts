/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { NotificationRead } from '../models/NotificationRead';
import type { PaginatedNotifications } from '../models/PaginatedNotifications';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class NotificationsService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * List Notifications Endpoint
     * List notifications for the current user.
     * @param projectId Filter by project
     * @param isRead Filter by read status
     * @param type Filter by notification type
     * @param page Page number
     * @param pageSize Items per page
     * @returns PaginatedNotifications Successful Response
     * @throws ApiError
     */
    public listNotificationsEndpointApiV1NotificationsGet(
        projectId?: (string | null),
        isRead?: (boolean | null),
        type?: (string | null),
        page: number = 1,
        pageSize: number = 20,
    ): CancelablePromise<PaginatedNotifications> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/notifications',
            query: {
                'project_id': projectId,
                'is_read': isRead,
                'type': type,
                'page': page,
                'page_size': pageSize,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get Unread Count Endpoint
     * Get count of unread notifications.
     * @param projectId Filter by project
     * @returns any Successful Response
     * @throws ApiError
     */
    public getUnreadCountEndpointApiV1NotificationsUnreadCountGet(
        projectId?: (string | null),
    ): CancelablePromise<any> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/notifications/unread-count',
            query: {
                'project_id': projectId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get Notification Endpoint
     * Get a specific notification.
     * @param notificationId
     * @returns NotificationRead Successful Response
     * @throws ApiError
     */
    public getNotificationEndpointApiV1NotificationsNotificationIdGet(
        notificationId: string,
    ): CancelablePromise<NotificationRead> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/notifications/{notification_id}',
            path: {
                'notification_id': notificationId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Delete Notification Endpoint
     * Delete a notification.
     * @param notificationId
     * @returns void
     * @throws ApiError
     */
    public deleteNotificationEndpointApiV1NotificationsNotificationIdDelete(
        notificationId: string,
    ): CancelablePromise<void> {
        return this.httpRequest.request({
            method: 'DELETE',
            url: '/api/v1/notifications/{notification_id}',
            path: {
                'notification_id': notificationId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Mark Notification Read
     * Mark a notification as read.
     * @param notificationId
     * @returns NotificationRead Successful Response
     * @throws ApiError
     */
    public markNotificationReadApiV1NotificationsNotificationIdReadPatch(
        notificationId: string,
    ): CancelablePromise<NotificationRead> {
        return this.httpRequest.request({
            method: 'PATCH',
            url: '/api/v1/notifications/{notification_id}/read',
            path: {
                'notification_id': notificationId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Mark All Notifications Read
     * Mark all unread notifications as read.
     * @param projectId Filter by project
     * @returns any Successful Response
     * @throws ApiError
     */
    public markAllNotificationsReadApiV1NotificationsReadAllPost(
        projectId?: (string | null),
    ): CancelablePromise<any> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/notifications/read-all',
            query: {
                'project_id': projectId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
}
