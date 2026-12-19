/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
/**
 * Request to enable MFA after verification.
 */
export type MFAEnableRequest = {
    code: string;
    backup_codes?: Array<string>;
};

