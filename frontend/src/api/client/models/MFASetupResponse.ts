/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
/**
 * Response when initiating MFA setup - includes QR code data.
 */
export type MFASetupResponse = {
    secret: string;
    qr_code_uri: string;
    backup_codes: Array<string>;
};

