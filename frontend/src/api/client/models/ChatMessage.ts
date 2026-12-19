/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
export type ChatMessage = {
    role: ChatMessage.role;
    content?: string;
    name?: (string | null);
    tool_calls?: null;
    tool_call_id?: (string | null);
};
export namespace ChatMessage {
    export enum role {
        SYSTEM = 'system',
        USER = 'user',
        ASSISTANT = 'assistant',
        TOOL = 'tool',
    }
}

