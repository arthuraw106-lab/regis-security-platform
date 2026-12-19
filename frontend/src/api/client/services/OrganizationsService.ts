/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { MembershipCreate } from '../models/MembershipCreate';
import type { MembershipRead } from '../models/MembershipRead';
import type { MembershipUpdate } from '../models/MembershipUpdate';
import type { OrganizationCreate } from '../models/OrganizationCreate';
import type { OrganizationRead } from '../models/OrganizationRead';
import type { OrganizationUpdate } from '../models/OrganizationUpdate';
import type { PaginatedResponse_MembershipRead_ } from '../models/PaginatedResponse_MembershipRead_';
import type { PaginatedResponse_OrganizationRead_ } from '../models/PaginatedResponse_OrganizationRead_';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class OrganizationsService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * Create Organization
     * Create a new organization.
     * @param requestBody
     * @returns OrganizationRead Successful Response
     * @throws ApiError
     */
    public createOrganizationApiV1OrganizationsOrganizationsPost(
        requestBody: OrganizationCreate,
    ): CancelablePromise<OrganizationRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/organizations/organizations',
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * List Organizations
     * List organizations accessible to the current user.
     * @param page
     * @param pageSize
     * @returns PaginatedResponse_OrganizationRead_ Successful Response
     * @throws ApiError
     */
    public listOrganizationsApiV1OrganizationsOrganizationsGet(
        page: number = 1,
        pageSize: number = 20,
    ): CancelablePromise<PaginatedResponse_OrganizationRead_> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/organizations/organizations',
            query: {
                'page': page,
                'page_size': pageSize,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get Organization
     * Get organization by ID.
     * @param orgId
     * @returns OrganizationRead Successful Response
     * @throws ApiError
     */
    public getOrganizationApiV1OrganizationsOrganizationsOrgIdGet(
        orgId: string,
    ): CancelablePromise<OrganizationRead> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/organizations/organizations/{org_id}',
            path: {
                'org_id': orgId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Update Organization
     * Update organization (owner only).
     * @param orgId
     * @param requestBody
     * @returns OrganizationRead Successful Response
     * @throws ApiError
     */
    public updateOrganizationApiV1OrganizationsOrganizationsOrgIdPatch(
        orgId: string,
        requestBody: OrganizationUpdate,
    ): CancelablePromise<OrganizationRead> {
        return this.httpRequest.request({
            method: 'PATCH',
            url: '/api/v1/organizations/organizations/{org_id}',
            path: {
                'org_id': orgId,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Delete Organization
     * Delete organization (owner only).
     * @param orgId
     * @returns void
     * @throws ApiError
     */
    public deleteOrganizationApiV1OrganizationsOrganizationsOrgIdDelete(
        orgId: string,
    ): CancelablePromise<void> {
        return this.httpRequest.request({
            method: 'DELETE',
            url: '/api/v1/organizations/organizations/{org_id}',
            path: {
                'org_id': orgId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Add Organization Member
     * Add a member to the organization (owner only).
     * @param orgId
     * @param requestBody
     * @returns MembershipRead Successful Response
     * @throws ApiError
     */
    public addOrganizationMemberApiV1OrganizationsOrganizationsOrgIdMembersPost(
        orgId: string,
        requestBody: MembershipCreate,
    ): CancelablePromise<MembershipRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/organizations/organizations/{org_id}/members',
            path: {
                'org_id': orgId,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * List Organization Members
     * List organization members.
     * @param orgId
     * @param page
     * @param pageSize
     * @returns PaginatedResponse_MembershipRead_ Successful Response
     * @throws ApiError
     */
    public listOrganizationMembersApiV1OrganizationsOrganizationsOrgIdMembersGet(
        orgId: string,
        page: number = 1,
        pageSize: number = 20,
    ): CancelablePromise<PaginatedResponse_MembershipRead_> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/organizations/organizations/{org_id}/members',
            path: {
                'org_id': orgId,
            },
            query: {
                'page': page,
                'page_size': pageSize,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get Organization Member
     * Get a specific organization member.
     * @param orgId
     * @param memberId
     * @returns MembershipRead Successful Response
     * @throws ApiError
     */
    public getOrganizationMemberApiV1OrganizationsOrganizationsOrgIdMembersMemberIdGet(
        orgId: string,
        memberId: string,
    ): CancelablePromise<MembershipRead> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/organizations/organizations/{org_id}/members/{member_id}',
            path: {
                'org_id': orgId,
                'member_id': memberId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Update Organization Member
     * Update an organization member's role (owner only).
     * @param orgId
     * @param memberId
     * @param requestBody
     * @returns MembershipRead Successful Response
     * @throws ApiError
     */
    public updateOrganizationMemberApiV1OrganizationsOrganizationsOrgIdMembersMemberIdPatch(
        orgId: string,
        memberId: string,
        requestBody: MembershipUpdate,
    ): CancelablePromise<MembershipRead> {
        return this.httpRequest.request({
            method: 'PATCH',
            url: '/api/v1/organizations/organizations/{org_id}/members/{member_id}',
            path: {
                'org_id': orgId,
                'member_id': memberId,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Remove Organization Member
     * Remove a member from the organization (owner only).
     * @param orgId
     * @param memberId
     * @returns void
     * @throws ApiError
     */
    public removeOrganizationMemberApiV1OrganizationsOrganizationsOrgIdMembersMemberIdDelete(
        orgId: string,
        memberId: string,
    ): CancelablePromise<void> {
        return this.httpRequest.request({
            method: 'DELETE',
            url: '/api/v1/organizations/organizations/{org_id}/members/{member_id}',
            path: {
                'org_id': orgId,
                'member_id': memberId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
}
