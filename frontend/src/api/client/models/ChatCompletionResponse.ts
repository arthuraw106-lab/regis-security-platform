/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { Choice } from './Choice';
import type { Usage } from './Usage';
export type ChatCompletionResponse = {
    id: string;
    object?: string;
    created: number;
    model: string;
    choices: Array<Choice>;
    usage: Usage;
    system_fingerprint?: (string | null);
};

