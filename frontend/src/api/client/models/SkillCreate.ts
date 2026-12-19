/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { SkillCategory } from './SkillCategory';
import type { SkillManifestSchema } from './SkillManifestSchema';
/**
 * Create skill request.
 */
export type SkillCreate = {
    name: string;
    version: string;
    category?: SkillCategory;
    description?: (string | null);
    manifest: SkillManifestSchema;
    source_code?: (string | null);
    source_url?: (string | null);
    approval_policy?: (string | null);
};

