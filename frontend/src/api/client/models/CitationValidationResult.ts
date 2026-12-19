/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
export type CitationValidationResult = {
    version_id: string;
    total_citations: number;
    valid_citations: number;
    invalid_citations: number;
    missing_sources: Array<string>;
    broken_links: Array<string>;
    issues: Array<string>;
};

