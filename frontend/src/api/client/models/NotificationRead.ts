/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { NotificationType } from './NotificationType';
export type NotificationRead = {
    type: NotificationType;
    title: string;
    message: string;
    data?: Record<string, any>;
    id: string;
    user_id: string;
    project_id: (string | null);
    is_read: boolean;
    read_at: (string | null);
    created_at: string;
    updated_at: string;
};

