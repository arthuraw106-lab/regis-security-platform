/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
/**
 * Request to create a provider credential.
 */
export type ProviderCredentialCreate = {
    /**
     * Provider identifier (e.g., 'anthropic', 'openai', 'gemini')
     */
    provider_id: string;
    /**
     * API key to encrypt and store
     */
    api_key: string;
    /**
     * Optional label for multiple credentials per provider
     */
    label?: (string | null);
};

