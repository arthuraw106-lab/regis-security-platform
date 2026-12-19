/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { SkillCategory } from './SkillCategory';
/**
 * Skill manifest schema for API.
 */
export type SkillManifestSchema = {
    name: string;
    version: string;
    category: SkillCategory;
    description: string;
    parameters: Record<string, any>;
    returns: Record<string, any>;
    examples?: Array<Record<string, any>>;
    requires_approval?: boolean;
    scope_definition?: Record<string, any>;
    allowed_tools?: Array<string>;
    max_duration_ms?: number;
    max_tokens?: number;
    budget_usd?: number;
};

