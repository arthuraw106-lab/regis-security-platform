/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { SkillManifestSchema } from './SkillManifestSchema';
/**
 * Update skill request.
 */
export type SkillUpdate = {
    description?: (string | null);
    manifest?: (SkillManifestSchema | null);
    source_code?: (string | null);
    source_url?: (string | null);
    approval_policy?: (string | null);
};

