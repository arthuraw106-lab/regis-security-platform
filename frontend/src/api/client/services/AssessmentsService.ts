/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { AnalyzerPluginCreate } from '../models/AnalyzerPluginCreate';
import type { AnalyzerPluginRead } from '../models/AnalyzerPluginRead';
import type { AnalyzerPluginUpdate } from '../models/AnalyzerPluginUpdate';
import type { AssessmentCreate } from '../models/AssessmentCreate';
import type { AssessmentKind } from '../models/AssessmentKind';
import type { AssessmentRead } from '../models/AssessmentRead';
import type { AssessmentStatus } from '../models/AssessmentStatus';
import type { AssessmentTemplateCreate } from '../models/AssessmentTemplateCreate';
import type { AssessmentTemplateRead } from '../models/AssessmentTemplateRead';
import type { AssessmentTemplateUpdate } from '../models/AssessmentTemplateUpdate';
import type { AssessmentUpdate } from '../models/AssessmentUpdate';
import type { EvidenceCreate } from '../models/EvidenceCreate';
import type { EvidenceRead } from '../models/EvidenceRead';
import type { EvidenceUpdate } from '../models/EvidenceUpdate';
import type { FindingCreate } from '../models/FindingCreate';
import type { FindingRead } from '../models/FindingRead';
import type { FindingSeverity } from '../models/FindingSeverity';
import { FindingStatus } from '../models/FindingStatus';
import type { FindingUpdate } from '../models/FindingUpdate';
import type { PaginatedResponse_AssessmentRead_ } from '../models/PaginatedResponse_AssessmentRead_';
import type { PaginatedResponse_FindingRead_ } from '../models/PaginatedResponse_FindingRead_';
import type { PaginatedResponse_ReportRead_ } from '../models/PaginatedResponse_ReportRead_';
import type { ReportCreate } from '../models/ReportCreate';
import type { ReportRead } from '../models/ReportRead';
import type { ReportStatus } from '../models/ReportStatus';
import type { ReportUpdate } from '../models/ReportUpdate';
import type { CancelablePromise } from '../core/CancelablePromise';
import type { BaseHttpRequest } from '../core/BaseHttpRequest';
export class AssessmentsService {
    constructor(public readonly httpRequest: BaseHttpRequest) {}
    /**
     * Create Assessment Template
     * Create a new assessment template.
     * @param projectId
     * @param requestBody
     * @returns AssessmentTemplateRead Successful Response
     * @throws ApiError
     */
    public createAssessmentTemplateApiV1ProjectsProjectIdAssessmentsAssessmentsTemplatesPost(
        projectId: string,
        requestBody: AssessmentTemplateCreate,
    ): CancelablePromise<AssessmentTemplateRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/assessments/assessments/templates',
            path: {
                'project_id': projectId,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * List Assessment Templates
     * List assessment templates for the organization.
     * @param projectId
     * @param kind
     * @param isActive
     * @returns AssessmentTemplateRead Successful Response
     * @throws ApiError
     */
    public listAssessmentTemplatesApiV1ProjectsProjectIdAssessmentsAssessmentsTemplatesGet(
        projectId: string,
        kind?: (AssessmentKind | null),
        isActive?: (boolean | null),
    ): CancelablePromise<Array<AssessmentTemplateRead>> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/assessments/assessments/templates',
            path: {
                'project_id': projectId,
            },
            query: {
                'kind': kind,
                'is_active': isActive,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get Assessment Template
     * Get an assessment template by ID.
     * @param templateId
     * @param projectId
     * @returns AssessmentTemplateRead Successful Response
     * @throws ApiError
     */
    public getAssessmentTemplateApiV1ProjectsProjectIdAssessmentsAssessmentsTemplatesTemplateIdGet(
        templateId: string,
        projectId: string,
    ): CancelablePromise<AssessmentTemplateRead> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/assessments/assessments/templates/{template_id}',
            path: {
                'template_id': templateId,
                'project_id': projectId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Update Assessment Template
     * Update an assessment template (org admin only).
     * @param templateId
     * @param projectId
     * @param requestBody
     * @returns AssessmentTemplateRead Successful Response
     * @throws ApiError
     */
    public updateAssessmentTemplateApiV1ProjectsProjectIdAssessmentsAssessmentsTemplatesTemplateIdPatch(
        templateId: string,
        projectId: string,
        requestBody: AssessmentTemplateUpdate,
    ): CancelablePromise<AssessmentTemplateRead> {
        return this.httpRequest.request({
            method: 'PATCH',
            url: '/api/v1/projects/{project_id}/assessments/assessments/templates/{template_id}',
            path: {
                'template_id': templateId,
                'project_id': projectId,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Delete Assessment Template
     * Delete an assessment template (org admin only).
     * @param templateId
     * @param projectId
     * @returns void
     * @throws ApiError
     */
    public deleteAssessmentTemplateApiV1ProjectsProjectIdAssessmentsAssessmentsTemplatesTemplateIdDelete(
        templateId: string,
        projectId: string,
    ): CancelablePromise<void> {
        return this.httpRequest.request({
            method: 'DELETE',
            url: '/api/v1/projects/{project_id}/assessments/assessments/templates/{template_id}',
            path: {
                'template_id': templateId,
                'project_id': projectId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Create Assessment
     * Create a new assessment.
     * @param projectId
     * @param requestBody
     * @returns AssessmentRead Successful Response
     * @throws ApiError
     */
    public createAssessmentApiV1ProjectsProjectIdAssessmentsAssessmentsPost(
        projectId: string,
        requestBody: AssessmentCreate,
    ): CancelablePromise<AssessmentRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/assessments/assessments',
            path: {
                'project_id': projectId,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * List Assessments
     * List assessments for the project.
     * @param projectId
     * @param status
     * @param kind
     * @param page
     * @param pageSize
     * @returns PaginatedResponse_AssessmentRead_ Successful Response
     * @throws ApiError
     */
    public listAssessmentsApiV1ProjectsProjectIdAssessmentsAssessmentsGet(
        projectId: string,
        status?: (AssessmentStatus | null),
        kind?: (AssessmentKind | null),
        page: number = 1,
        pageSize: number = 20,
    ): CancelablePromise<PaginatedResponse_AssessmentRead_> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/assessments/assessments',
            path: {
                'project_id': projectId,
            },
            query: {
                'status': status,
                'kind': kind,
                'page': page,
                'page_size': pageSize,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get Assessment
     * Get an assessment by ID.
     * @param projectId
     * @param assessmentId
     * @returns AssessmentRead Successful Response
     * @throws ApiError
     */
    public getAssessmentApiV1ProjectsProjectIdAssessmentsAssessmentsAssessmentIdGet(
        projectId: string,
        assessmentId: string,
    ): CancelablePromise<AssessmentRead> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/assessments/assessments/{assessment_id}',
            path: {
                'project_id': projectId,
                'assessment_id': assessmentId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Update Assessment
     * Update an assessment.
     * @param projectId
     * @param assessmentId
     * @param requestBody
     * @returns AssessmentRead Successful Response
     * @throws ApiError
     */
    public updateAssessmentApiV1ProjectsProjectIdAssessmentsAssessmentsAssessmentIdPatch(
        projectId: string,
        assessmentId: string,
        requestBody: AssessmentUpdate,
    ): CancelablePromise<AssessmentRead> {
        return this.httpRequest.request({
            method: 'PATCH',
            url: '/api/v1/projects/{project_id}/assessments/assessments/{assessment_id}',
            path: {
                'project_id': projectId,
                'assessment_id': assessmentId,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Delete Assessment
     * Delete an assessment (org admin only).
     * @param projectId
     * @param assessmentId
     * @returns void
     * @throws ApiError
     */
    public deleteAssessmentApiV1ProjectsProjectIdAssessmentsAssessmentsAssessmentIdDelete(
        projectId: string,
        assessmentId: string,
    ): CancelablePromise<void> {
        return this.httpRequest.request({
            method: 'DELETE',
            url: '/api/v1/projects/{project_id}/assessments/assessments/{assessment_id}',
            path: {
                'project_id': projectId,
                'assessment_id': assessmentId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Approve Assessment Scope
     * Approve assessment scope.
     * @param projectId
     * @param assessmentId
     * @returns AssessmentRead Successful Response
     * @throws ApiError
     */
    public approveAssessmentScopeApiV1ProjectsProjectIdAssessmentsAssessmentsAssessmentIdApproveScopePost(
        projectId: string,
        assessmentId: string,
    ): CancelablePromise<AssessmentRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/assessments/assessments/{assessment_id}/approve-scope',
            path: {
                'project_id': projectId,
                'assessment_id': assessmentId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Approve Assessment Plan
     * Approve assessment plan and start execution.
     * @param projectId
     * @param assessmentId
     * @returns AssessmentRead Successful Response
     * @throws ApiError
     */
    public approveAssessmentPlanApiV1ProjectsProjectIdAssessmentsAssessmentsAssessmentIdApprovePlanPost(
        projectId: string,
        assessmentId: string,
    ): CancelablePromise<AssessmentRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/assessments/assessments/{assessment_id}/approve-plan',
            path: {
                'project_id': projectId,
                'assessment_id': assessmentId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Create Finding
     * Create a new finding.
     * @param projectId
     * @param requestBody
     * @returns FindingRead Successful Response
     * @throws ApiError
     */
    public createFindingApiV1ProjectsProjectIdAssessmentsAssessmentsFindingsPost(
        projectId: string,
        requestBody: FindingCreate,
    ): CancelablePromise<FindingRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/assessments/assessments/findings',
            path: {
                'project_id': projectId,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * List Findings
     * List findings for the project.
     * @param projectId
     * @param assessmentId
     * @param status
     * @param severity
     * @param page
     * @param pageSize
     * @returns PaginatedResponse_FindingRead_ Successful Response
     * @throws ApiError
     */
    public listFindingsApiV1ProjectsProjectIdAssessmentsAssessmentsFindingsGet(
        projectId: string,
        assessmentId?: (string | null),
        status?: (FindingStatus | null),
        severity?: (FindingSeverity | null),
        page: number = 1,
        pageSize: number = 20,
    ): CancelablePromise<PaginatedResponse_FindingRead_> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/assessments/assessments/findings',
            path: {
                'project_id': projectId,
            },
            query: {
                'assessment_id': assessmentId,
                'status': status,
                'severity': severity,
                'page': page,
                'page_size': pageSize,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get Finding
     * Get a finding by ID.
     * @param projectId
     * @param findingId
     * @returns FindingRead Successful Response
     * @throws ApiError
     */
    public getFindingApiV1ProjectsProjectIdAssessmentsAssessmentsFindingsFindingIdGet(
        projectId: string,
        findingId: string,
    ): CancelablePromise<FindingRead> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/assessments/assessments/findings/{finding_id}',
            path: {
                'project_id': projectId,
                'finding_id': findingId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Update Finding
     * Update a finding.
     * @param projectId
     * @param findingId
     * @param requestBody
     * @returns FindingRead Successful Response
     * @throws ApiError
     */
    public updateFindingApiV1ProjectsProjectIdAssessmentsAssessmentsFindingsFindingIdPatch(
        projectId: string,
        findingId: string,
        requestBody: FindingUpdate,
    ): CancelablePromise<FindingRead> {
        return this.httpRequest.request({
            method: 'PATCH',
            url: '/api/v1/projects/{project_id}/assessments/assessments/findings/{finding_id}',
            path: {
                'project_id': projectId,
                'finding_id': findingId,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Delete Finding
     * Delete a finding (org admin only).
     * @param projectId
     * @param findingId
     * @returns void
     * @throws ApiError
     */
    public deleteFindingApiV1ProjectsProjectIdAssessmentsAssessmentsFindingsFindingIdDelete(
        projectId: string,
        findingId: string,
    ): CancelablePromise<void> {
        return this.httpRequest.request({
            method: 'DELETE',
            url: '/api/v1/projects/{project_id}/assessments/assessments/findings/{finding_id}',
            path: {
                'project_id': projectId,
                'finding_id': findingId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Verify Finding
     * Verify a finding (move from VERIFICATION_PENDING to VERIFIED).
     * @param projectId
     * @param findingId
     * @param verificationNote
     * @returns FindingRead Successful Response
     * @throws ApiError
     */
    public verifyFindingApiV1ProjectsProjectIdAssessmentsAssessmentsFindingsFindingIdVerifyPost(
        projectId: string,
        findingId: string,
        verificationNote?: (string | null),
    ): CancelablePromise<FindingRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/assessments/assessments/findings/{finding_id}/verify',
            path: {
                'project_id': projectId,
                'finding_id': findingId,
            },
            query: {
                'verification_note': verificationNote,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Triage Finding
     * Triage a finding (move from AI_PROPOSED/VERIFIED to TRIAGED/ACCEPTED/REJECTED).
     * @param projectId
     * @param findingId
     * @param triageNote
     * @param newStatus
     * @returns FindingRead Successful Response
     * @throws ApiError
     */
    public triageFindingApiV1ProjectsProjectIdAssessmentsAssessmentsFindingsFindingIdTriagePost(
        projectId: string,
        findingId: string,
        triageNote?: (string | null),
        newStatus: FindingStatus = FindingStatus.TRIAGED,
    ): CancelablePromise<FindingRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/assessments/assessments/findings/{finding_id}/triage',
            path: {
                'project_id': projectId,
                'finding_id': findingId,
            },
            query: {
                'triage_note': triageNote,
                'new_status': newStatus,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Create Evidence
     * Add evidence to a finding.
     * @param projectId
     * @param requestBody
     * @returns EvidenceRead Successful Response
     * @throws ApiError
     */
    public createEvidenceApiV1ProjectsProjectIdAssessmentsAssessmentsEvidencePost(
        projectId: string,
        requestBody: EvidenceCreate,
    ): CancelablePromise<EvidenceRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/assessments/assessments/evidence',
            path: {
                'project_id': projectId,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get Evidence
     * Get evidence by ID.
     * @param projectId
     * @param evidenceId
     * @returns EvidenceRead Successful Response
     * @throws ApiError
     */
    public getEvidenceApiV1ProjectsProjectIdAssessmentsAssessmentsEvidenceEvidenceIdGet(
        projectId: string,
        evidenceId: string,
    ): CancelablePromise<EvidenceRead> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/assessments/assessments/evidence/{evidence_id}',
            path: {
                'project_id': projectId,
                'evidence_id': evidenceId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Update Evidence
     * Update evidence (including redaction).
     * @param projectId
     * @param evidenceId
     * @param requestBody
     * @returns EvidenceRead Successful Response
     * @throws ApiError
     */
    public updateEvidenceApiV1ProjectsProjectIdAssessmentsAssessmentsEvidenceEvidenceIdPatch(
        projectId: string,
        evidenceId: string,
        requestBody: EvidenceUpdate,
    ): CancelablePromise<EvidenceRead> {
        return this.httpRequest.request({
            method: 'PATCH',
            url: '/api/v1/projects/{project_id}/assessments/assessments/evidence/{evidence_id}',
            path: {
                'project_id': projectId,
                'evidence_id': evidenceId,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Delete Evidence
     * Delete evidence.
     * @param projectId
     * @param evidenceId
     * @returns void
     * @throws ApiError
     */
    public deleteEvidenceApiV1ProjectsProjectIdAssessmentsAssessmentsEvidenceEvidenceIdDelete(
        projectId: string,
        evidenceId: string,
    ): CancelablePromise<void> {
        return this.httpRequest.request({
            method: 'DELETE',
            url: '/api/v1/projects/{project_id}/assessments/assessments/evidence/{evidence_id}',
            path: {
                'project_id': projectId,
                'evidence_id': evidenceId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Create Report
     * Create a new report.
     * @param projectId
     * @param requestBody
     * @returns ReportRead Successful Response
     * @throws ApiError
     */
    public createReportApiV1ProjectsProjectIdAssessmentsAssessmentsReportsPost(
        projectId: string,
        requestBody: ReportCreate,
    ): CancelablePromise<ReportRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/assessments/assessments/reports',
            path: {
                'project_id': projectId,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * List Reports
     * List reports for the project.
     * @param projectId
     * @param assessmentId
     * @param status
     * @param page
     * @param pageSize
     * @returns PaginatedResponse_ReportRead_ Successful Response
     * @throws ApiError
     */
    public listReportsApiV1ProjectsProjectIdAssessmentsAssessmentsReportsGet(
        projectId: string,
        assessmentId?: (string | null),
        status?: (ReportStatus | null),
        page: number = 1,
        pageSize: number = 20,
    ): CancelablePromise<PaginatedResponse_ReportRead_> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/assessments/assessments/reports',
            path: {
                'project_id': projectId,
            },
            query: {
                'assessment_id': assessmentId,
                'status': status,
                'page': page,
                'page_size': pageSize,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get Report
     * Get a report by ID.
     * @param projectId
     * @param reportId
     * @returns ReportRead Successful Response
     * @throws ApiError
     */
    public getReportApiV1ProjectsProjectIdAssessmentsAssessmentsReportsReportIdGet(
        projectId: string,
        reportId: string,
    ): CancelablePromise<ReportRead> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/assessments/assessments/reports/{report_id}',
            path: {
                'project_id': projectId,
                'report_id': reportId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Update Report
     * Update a report.
     * @param projectId
     * @param reportId
     * @param requestBody
     * @returns ReportRead Successful Response
     * @throws ApiError
     */
    public updateReportApiV1ProjectsProjectIdAssessmentsAssessmentsReportsReportIdPatch(
        projectId: string,
        reportId: string,
        requestBody: ReportUpdate,
    ): CancelablePromise<ReportRead> {
        return this.httpRequest.request({
            method: 'PATCH',
            url: '/api/v1/projects/{project_id}/assessments/assessments/reports/{report_id}',
            path: {
                'project_id': projectId,
                'report_id': reportId,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Delete Report
     * Delete a report.
     * @param projectId
     * @param reportId
     * @returns void
     * @throws ApiError
     */
    public deleteReportApiV1ProjectsProjectIdAssessmentsAssessmentsReportsReportIdDelete(
        projectId: string,
        reportId: string,
    ): CancelablePromise<void> {
        return this.httpRequest.request({
            method: 'DELETE',
            url: '/api/v1/projects/{project_id}/assessments/assessments/reports/{report_id}',
            path: {
                'project_id': projectId,
                'report_id': reportId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Submit Report For Review
     * Submit report for review.
     * @param projectId
     * @param reportId
     * @returns ReportRead Successful Response
     * @throws ApiError
     */
    public submitReportForReviewApiV1ProjectsProjectIdAssessmentsAssessmentsReportsReportIdSubmitReviewPost(
        projectId: string,
        reportId: string,
    ): CancelablePromise<ReportRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/assessments/assessments/reports/{report_id}/submit-review',
            path: {
                'project_id': projectId,
                'report_id': reportId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Approve Report
     * Approve a report.
     * @param projectId
     * @param reportId
     * @returns ReportRead Successful Response
     * @throws ApiError
     */
    public approveReportApiV1ProjectsProjectIdAssessmentsAssessmentsReportsReportIdApprovePost(
        projectId: string,
        reportId: string,
    ): CancelablePromise<ReportRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/assessments/assessments/reports/{report_id}/approve',
            path: {
                'project_id': projectId,
                'report_id': reportId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Release Report
     * Release a report.
     * @param projectId
     * @param reportId
     * @returns ReportRead Successful Response
     * @throws ApiError
     */
    public releaseReportApiV1ProjectsProjectIdAssessmentsAssessmentsReportsReportIdReleasePost(
        projectId: string,
        reportId: string,
    ): CancelablePromise<ReportRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/assessments/assessments/reports/{report_id}/release',
            path: {
                'project_id': projectId,
                'report_id': reportId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Create Analyzer Plugin
     * Create a new analyzer plugin.
     * @param projectId
     * @param requestBody
     * @returns AnalyzerPluginRead Successful Response
     * @throws ApiError
     */
    public createAnalyzerPluginApiV1ProjectsProjectIdAssessmentsAssessmentsAnalyzersPost(
        projectId: string,
        requestBody: AnalyzerPluginCreate,
    ): CancelablePromise<AnalyzerPluginRead> {
        return this.httpRequest.request({
            method: 'POST',
            url: '/api/v1/projects/{project_id}/assessments/assessments/analyzers',
            path: {
                'project_id': projectId,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * List Analyzer Plugins
     * List analyzer plugins for the organization.
     * @param projectId
     * @param kind
     * @param isActive
     * @returns AnalyzerPluginRead Successful Response
     * @throws ApiError
     */
    public listAnalyzerPluginsApiV1ProjectsProjectIdAssessmentsAssessmentsAnalyzersGet(
        projectId: string,
        kind?: (AssessmentKind | null),
        isActive?: (boolean | null),
    ): CancelablePromise<Array<AnalyzerPluginRead>> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/assessments/assessments/analyzers',
            path: {
                'project_id': projectId,
            },
            query: {
                'kind': kind,
                'is_active': isActive,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Get Analyzer Plugin
     * Get an analyzer plugin by ID.
     * @param pluginId
     * @param projectId
     * @returns AnalyzerPluginRead Successful Response
     * @throws ApiError
     */
    public getAnalyzerPluginApiV1ProjectsProjectIdAssessmentsAssessmentsAnalyzersPluginIdGet(
        pluginId: string,
        projectId: string,
    ): CancelablePromise<AnalyzerPluginRead> {
        return this.httpRequest.request({
            method: 'GET',
            url: '/api/v1/projects/{project_id}/assessments/assessments/analyzers/{plugin_id}',
            path: {
                'plugin_id': pluginId,
                'project_id': projectId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Update Analyzer Plugin
     * Update an analyzer plugin.
     * @param pluginId
     * @param projectId
     * @param requestBody
     * @returns AnalyzerPluginRead Successful Response
     * @throws ApiError
     */
    public updateAnalyzerPluginApiV1ProjectsProjectIdAssessmentsAssessmentsAnalyzersPluginIdPatch(
        pluginId: string,
        projectId: string,
        requestBody: AnalyzerPluginUpdate,
    ): CancelablePromise<AnalyzerPluginRead> {
        return this.httpRequest.request({
            method: 'PATCH',
            url: '/api/v1/projects/{project_id}/assessments/assessments/analyzers/{plugin_id}',
            path: {
                'plugin_id': pluginId,
                'project_id': projectId,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                422: `Validation Error`,
            },
        });
    }
    /**
     * Delete Analyzer Plugin
     * Delete an analyzer plugin.
     * @param pluginId
     * @param projectId
     * @returns void
     * @throws ApiError
     */
    public deleteAnalyzerPluginApiV1ProjectsProjectIdAssessmentsAssessmentsAnalyzersPluginIdDelete(
        pluginId: string,
        projectId: string,
    ): CancelablePromise<void> {
        return this.httpRequest.request({
            method: 'DELETE',
            url: '/api/v1/projects/{project_id}/assessments/assessments/analyzers/{plugin_id}',
            path: {
                'plugin_id': pluginId,
                'project_id': projectId,
            },
            errors: {
                422: `Validation Error`,
            },
        });
    }
}
