/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { SkillRead } from './SkillRead';
/**
 * Paginated skill list.
 */
export type SkillListResponse = {
    items: Array<SkillRead>;
    total: number;
    page: number;
    page_size: number;
};

