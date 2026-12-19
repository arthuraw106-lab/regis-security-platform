/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ChatMessage } from './ChatMessage';
export type ChatCompletionRequest = {
    model: string;
    messages: Array<ChatMessage>;
    temperature?: (number | null);
    top_p?: (number | null);
    max_tokens?: (number | null);
    stream?: boolean;
    stop?: (Array<string> | string | null);
    presence_penalty?: (number | null);
    frequency_penalty?: (number | null);
    response_format?: (Record<string, any> | null);
    tools?: null;
    tool_choice?: (string | Record<string, any> | null);
    user?: (string | null);
};

