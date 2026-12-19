/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ScopeAssetRead } from './ScopeAssetRead';
export type AssetWithScopeAssets = {
    kind: string;
    name: string;
    locator: string;
    asset_metadata?: Record<string, any>;
    id: string;
    project_id: string;
    content_sha256?: (string | null);
    storage_key?: (string | null);
    status: string;
    created_at: string;
    updated_at: string;
    scope_assets?: Array<ScopeAssetRead>;
};

