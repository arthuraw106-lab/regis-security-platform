/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { SkillCategory } from './SkillCategory';
import type { SkillStatus } from './SkillStatus';
/**
 * Skill response.
 */
export type SkillRead = {
    id: string;
    project_id: string;
    name: string;
    version: string;
    category: SkillCategory;
    description: (string | null);
    manifest: Record<string, any>;
    source_code: (string | null);
    source_url: (string | null);
    status: SkillStatus;
    approved_at: (string | null);
    approved_by: (string | null);
    approval_policy: (string | null);
    deprecated_at: (string | null);
    deprecated_by: (string | null);
    deprecation_reason: (string | null);
    created_at: string;
    updated_at: string;
};

