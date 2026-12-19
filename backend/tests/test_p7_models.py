"""Test P7 models work correctly."""
import uuid
from datetime import datetime
import pytest
from sqlalchemy import select

from regis.db import (
    ReportSection,
    FindingVersion,
    FindingReference,
    FindingLink,
    VulnerabilityReference,
    FindingTaskLink,
    AssessmentStageLog,
    ReportSectionKind,
    FindingOrigin,
    SeverityBasis,
    ConfidenceLevel,
    VerificationStatus,
    FindingLinkType,
    ReferenceKind,
    VulnRefStatus,
    AssessmentStage,
    User,
    Project,
    Report,
    Finding,
    Assessment,
    FindingStatus,
    FindingSeverity,
    ReportStatus,
    ReportFormat,
    AssessmentKind,
    AssessmentStatus,
    AssessmentTemplate,
)
from regis.db.models import Organization, Membership


@pytest.mark.asyncio
async def test_p7_models(db_session):
    """Test that all P7 models can be created and persisted."""
    # Create test data
    org = Organization(id=str(uuid.uuid4()), name="Test Org", slug="test-org")
    db_session.add(org)

    user = User(
        id=str(uuid.uuid4()),
        email="test@example.com",
        password_hash="hash",
        is_active=True,
    )
    db_session.add(user)

    project = Project(
        id=str(uuid.uuid4()),
        name="Test Project",
        slug="test-project",
        owner_id=user.id,
        org_id=org.id,
    )
    db_session.add(project)

    membership = Membership(user_id=user.id, org_id=org.id, role="project_admin")
    db_session.add(membership)

    template = AssessmentTemplate(
        id=str(uuid.uuid4()),
        org_id=org.id,
        name="Test Template",
        kind=AssessmentKind.CODE_REVIEW,
        template_spec={},
        required_approvers=[],
        created_by=user.id,
    )
    db_session.add(template)
    await db_session.commit()

    assessment = Assessment(
        id=str(uuid.uuid4()),
        org_id=org.id,
        project_id=project.id,
        template_id=template.id,
        name="Test Assessment",
        kind=AssessmentKind.CODE_REVIEW,
        status=AssessmentStatus.DRAFT,
        scope={},
        plan_snapshot={},
        created_by=user.id,
    )
    db_session.add(assessment)

    finding = Finding(
        id=str(uuid.uuid4()),
        org_id=org.id,
        project_id=project.id,
        assessment_id=assessment.id,
        title="Test Finding",
        description="Description",
        severity=FindingSeverity.MEDIUM,
        status=FindingStatus.AI_PROPOSED,
        fingerprint="abc123",
    )
    db_session.add(finding)

    report = Report(
        id=str(uuid.uuid4()),
        org_id=org.id,
        project_id=project.id,
        assessment_id=assessment.id,
        title="Test Report",
        version=1,
        status=ReportStatus.DRAFT,
        format=ReportFormat.MARKDOWN,
        generated_by=user.id,
    )
    db_session.add(report)

    await db_session.commit()

    # Test ReportSection
    section = ReportSection(
        org_id=org.id,
        report_id=report.id,
        version_no=1,
        position=1,
        kind=ReportSectionKind.EXECUTIVE_SUMMARY,
        body_markdown="# Executive Summary\n\nContent here.",
        generated_by_kind="human",
        reviewed_by=user.id,
    )
    db_session.add(section)

    # Test FindingVersion
    version = FindingVersion(
        finding_id=finding.id,
        version_no=1,
        changed_by_kind="human",
        changed_by_id=user.id,
        change_type="created",
        diff={"title": "Test Finding"},
        note="Initial version",
    )
    db_session.add(version)

    # Test FindingReference
    ref = FindingReference(
        finding_id=finding.id,
        ref_kind=ReferenceKind.CWE,
        ref_id="CWE-79",
        concept_id=None,
        verified=True,
    )
    db_session.add(ref)

    # Test FindingLink (self-referential test)
    finding2 = Finding(
        id=str(uuid.uuid4()),
        org_id=org.id,
        project_id=project.id,
        assessment_id=assessment.id,
        title="Related Finding",
        description="Related",
        severity=FindingSeverity.LOW,
        status=FindingStatus.AI_PROPOSED,
        fingerprint="def456",
    )
    db_session.add(finding2)
    await db_session.commit()

    link = FindingLink(
        finding_id=finding.id,
        related_finding_id=finding2.id,
        link_type=FindingLinkType.RELATED,
        created_by=user.id,
        confidence=0.8,
    )
    db_session.add(link)

    # Test VulnerabilityReference
    vuln_ref = VulnerabilityReference(
        org_id=org.id,
        kind=ReferenceKind.CVE,
        external_id="CVE-2023-1234",
        title="Test Vulnerability",
        summary_short="A test vulnerability",
        published_at=datetime.now(),
        modified_at=datetime.now(),
        cvss_records=[
            {
                "version": "3.1",
                "vector": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",
                "score": 9.8,
            }
        ],
        affected=[{"product": "test", "version": "1.0"}],
        status=VulnRefStatus.ACTIVE,
        source_id=None,
        last_verified_at=datetime.now(),
        concept_id=None,
    )
    db_session.add(vuln_ref)

    # Test FindingTaskLink
    task_link = FindingTaskLink(
        finding_id=finding.id,
        task_run_id=None,
        node_id="test_node",
        attempt_id=None,
    )
    db_session.add(task_link)

    # Test AssessmentStageLog
    stage_log = AssessmentStageLog(
        assessment_id=assessment.id,
        from_stage=None,
        to_stage=AssessmentStage.CREATED,
        actor_kind="human",
        actor_id=user.id,
        guard_results={},
    )
    db_session.add(stage_log)

    await db_session.commit()

    # Verify all created
    sections = (await db_session.execute(select(ReportSection))).scalars().all()
    versions = (await db_session.execute(select(FindingVersion))).scalars().all()
    refs = (await db_session.execute(select(FindingReference))).scalars().all()
    links = (await db_session.execute(select(FindingLink))).scalars().all()
    vuln_refs = (await db_session.execute(select(VulnerabilityReference))).scalars().all()
    task_links = (await db_session.execute(select(FindingTaskLink))).scalars().all()
    stage_logs = (await db_session.execute(select(AssessmentStageLog))).scalars().all()

    assert len(sections) == 1
    assert len(versions) == 1
    assert len(refs) == 1
    assert len(links) == 1
    assert len(vuln_refs) == 1
    assert len(task_links) == 1
    assert len(stage_logs) == 1

    # Verify content
    assert sections[0].kind == ReportSectionKind.EXECUTIVE_SUMMARY
    assert versions[0].change_type == "created"
    assert refs[0].ref_kind == ReferenceKind.CWE
    assert links[0].link_type == FindingLinkType.RELATED
    assert vuln_refs[0].kind == ReferenceKind.CVE
    assert vuln_refs[0].external_id == "CVE-2023-1234"
    assert task_links[0].node_id == "test_node"
    assert stage_logs[0].to_stage == AssessmentStage.CREATED

    print("All P7 models work correctly!")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
