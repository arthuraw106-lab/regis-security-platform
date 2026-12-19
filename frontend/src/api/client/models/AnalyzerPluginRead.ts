/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { AssessmentKind } from './AssessmentKind';
export type AnalyzerPluginRead = {
    id: string;
    org_id: string;
    name: string;
    description: (string | null);
    kind: AssessmentKind;
    entry_point: string;
    config_schema: Record<string, any>;
    default_config: Record<string, any>;
    required_skills: Array<string>;
    supported_languages: Array<string>;
    is_active: boolean;
    version: string;
    created_at: string;
    updated_at: string;
};

