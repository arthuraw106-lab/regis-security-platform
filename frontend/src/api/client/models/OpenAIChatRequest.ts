/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
/**
 * OpenAI-compatible chat completion request.
 */
export type OpenAIChatRequest = {
    model: string;
    messages: Array<Record<string, any>>;
    temperature?: (number | null);
    top_p?: (number | null);
    max_tokens?: (number | null);
    stream?: boolean;
    stop?: (Array<string> | string | null);
    presence_penalty?: (number | null);
    frequency_penalty?: (number | null);
    user?: (string | null);
    tools?: null;
    tool_choice?: (string | Record<string, any> | null);
    response_format?: (Record<string, any> | null);
};

