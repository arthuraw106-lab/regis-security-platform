"""Tests for P8: Memory, Diagnostics, Observability models (docs 16, 18, 24)."""

import pytest
from datetime import datetime, timedelta, timezone
import uuid

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from regis.db import (
    MemoryLayer, MemoryKind, MemoryState, MemoryOrigin, MemoryConfidence, MemorySensitivity,
    DiagnosticSubjectKind, DiagnosticReportStatus, DiagnosticHypothesisClass,
    DiagnosticHypothesisGeneratedBy, ErrorOccurrenceStatus,
    MemoryRecord, MemoryVersion, MemoryAccessLog,
    DiagnosticReport, DiagnosticHypothesis, ErrorOccurrence,
    User, Project,
)
from regis.db.models import Organization as Org, Membership


class TestMemoryModels:
    """Tests for Memory system (doc 16)."""

    @pytest.fixture
    async def user_and_org(self, db_session: AsyncSession):
        """Create a user and org for testing."""
        org = Org(id=str(uuid.uuid4()), name="Test Org", slug="test-org")
        db_session.add(org)

        user = User(
            id=str(uuid.uuid4()),
            email="test@example.com",
            password_hash="hash",
            is_active=True,
        )
        db_session.add(user)

        # Create membership to associate user with org
        membership = Membership(user_id=user.id, org_id=org.id, role="project_admin")
        db_session.add(membership)

        await db_session.flush()
        return user, org

    @pytest.fixture
    async def project(self, db_session: AsyncSession, user_and_org):
        """Create a project for testing."""
        user, org = user_and_org
        proj = Project(
            id=str(uuid.uuid4()),
            org_id=org.id,
            name="Test Project",
            slug="test-project",
            owner_id=user.id,
        )
        db_session.add(proj)
        await db_session.flush()
        return proj

    async def test_memory_record_basic(self, db_session: AsyncSession, user_and_org, project):
        """Test basic memory record creation."""
        user, org = user_and_org

        mem = MemoryRecord(
            id=str(uuid.uuid4()),
            org_id=org.id,
            project_id=project.id,
            user_id=None,
            layer=MemoryLayer.PROJECT,
            kind=MemoryKind.FACT,
            title="Test fact",
            body="This is a test fact about the project.",
            lang="en",
            state=MemoryState.ACTIVE,
            origin=MemoryOrigin.AGENT,
            confidence=MemoryConfidence.HIGH,
            sensitivity=MemorySensitivity.NORMAL,
            provenance={"source": "agent_analysis", "confidence": 0.9},
            current_version=1,
            created_by_kind="agent",
            created_by_id=user.id,
        )
        db_session.add(mem)
        await db_session.flush()

        # Reload and verify
        result = await db_session.execute(select(MemoryRecord).where(MemoryRecord.id == mem.id))
        loaded = result.scalar_one()
        assert loaded.layer == MemoryLayer.PROJECT
        assert loaded.kind == MemoryKind.FACT
        assert loaded.state == MemoryState.ACTIVE
        assert loaded.origin == MemoryOrigin.AGENT
        assert loaded.confidence == MemoryConfidence.HIGH
        assert loaded.sensitivity == MemorySensitivity.NORMAL
        assert loaded.provenance["source"] == "agent_analysis"
        assert loaded.current_version == 1

    async def test_memory_record_layer_scope_constraint(self, db_session: AsyncSession, user_and_org, project):
        """Test layer/scope constraint enforcement."""
        user, org = user_and_org

        # Session layer requires project_id, no user_id
        mem = MemoryRecord(
            id=str(uuid.uuid4()),
            org_id=org.id,
            project_id=project.id,
            user_id=None,
            layer=MemoryLayer.SESSION,
            kind=MemoryKind.FACT,
            body="Session fact",
            state=MemoryState.ACTIVE,
            origin=MemoryOrigin.AGENT,
            confidence=MemoryConfidence.MEDIUM,
            sensitivity=MemorySensitivity.NORMAL,
            provenance={},
            created_by_kind="agent",
            created_by_id=user.id,
        )
        db_session.add(mem)
        await db_session.flush()

        # Project layer requires project_id, no user_id
        mem2 = MemoryRecord(
            id=str(uuid.uuid4()),
            org_id=org.id,
            project_id=project.id,
            user_id=None,
            layer=MemoryLayer.PROJECT,
            kind=MemoryKind.DECISION,
            body="Project decision",
            state=MemoryState.ACTIVE,
            origin=MemoryOrigin.HUMAN,
            confidence=MemoryConfidence.HIGH,
            sensitivity=MemorySensitivity.NORMAL,
            provenance={},
            created_by_kind="human",
            created_by_id=user.id,
        )
        db_session.add(mem2)
        await db_session.flush()

        # User layer requires user_id, no project_id
        mem3 = MemoryRecord(
            id=str(uuid.uuid4()),
            org_id=org.id,
            project_id=None,
            user_id=user.id,
            layer=MemoryLayer.USER,
            kind=MemoryKind.PREFERENCE,
            body="User preference",
            state=MemoryState.ACTIVE,
            origin=MemoryOrigin.HUMAN,
            confidence=MemoryConfidence.HIGH,
            sensitivity=MemorySensitivity.NORMAL,
            provenance={},
            created_by_kind="human",
            created_by_id=user.id,
        )
        db_session.add(mem3)
        await db_session.flush()

        # Team layer requires neither project_id nor user_id
        mem4 = MemoryRecord(
            id=str(uuid.uuid4()),
            org_id=org.id,
            project_id=None,
            user_id=None,
            layer=MemoryLayer.TEAM,
            kind=MemoryKind.CONSTRAINT,
            body="Team constraint",
            state=MemoryState.ACTIVE,
            origin=MemoryOrigin.SYSTEM_SUMMARY,
            confidence=MemoryConfidence.HIGH,
            sensitivity=MemorySensitivity.NORMAL,
            provenance={},
            created_by_kind="agent",
            created_by_id=user.id,
        )
        db_session.add(mem4)
        await db_session.flush()

        await db_session.commit()
        # All should succeed

    async def test_memory_version_history(self, db_session: AsyncSession, user_and_org, project):
        """Test append-only version history."""
        user, org = user_and_org

        mem = MemoryRecord(
            id=str(uuid.uuid4()),
            org_id=org.id,
            project_id=project.id,
            layer=MemoryLayer.PROJECT,
            kind=MemoryKind.FACT,
            body="Original fact",
            state=MemoryState.ACTIVE,
            origin=MemoryOrigin.AGENT,
            confidence=MemoryConfidence.MEDIUM,
            sensitivity=MemorySensitivity.NORMAL,
            provenance={},
            current_version=1,
            created_by_kind="agent",
            created_by_id=user.id,
        )
        db_session.add(mem)
        await db_session.flush()

        # Create version 1 (initial)
        v1 = MemoryVersion(
            id=str(uuid.uuid4()),
            memory_id=mem.id,
            version_no=1,
            body="Original fact",
            changed_by=user.id,
            change_note="Initial creation",
        )
        db_session.add(v1)
        await db_session.flush()

        # Create version 2
        v2 = MemoryVersion(
            id=str(uuid.uuid4()),
            memory_id=mem.id,
            version_no=2,
            body="Updated fact with new info",
            changed_by=user.id,
            change_note="Added new information",
        )
        db_session.add(v2)
        await db_session.flush()

        # Verify versions
        result = await db_session.execute(
            select(MemoryVersion).where(MemoryVersion.memory_id == mem.id).order_by(MemoryVersion.version_no)
        )
        versions = result.scalars().all()
        assert len(versions) == 2
        assert versions[0].version_no == 1
        assert versions[1].version_no == 2
        assert versions[1].body == "Updated fact with new info"

    async def test_memory_access_log(self, db_session: AsyncSession, user_and_org, project):
        """Test memory access logging for auditing."""
        user, org = user_and_org

        mem = MemoryRecord(
            id=str(uuid.uuid4()),
            org_id=org.id,
            project_id=project.id,
            layer=MemoryLayer.PROJECT,
            kind=MemoryKind.FACT,
            body="Test fact",
            state=MemoryState.ACTIVE,
            origin=MemoryOrigin.AGENT,
            confidence=MemoryConfidence.MEDIUM,
            sensitivity=MemorySensitivity.NORMAL,
            provenance={},
            created_by_kind="agent",
            created_by_id=user.id,
        )
        db_session.add(mem)
        await db_session.flush()

        # Log access
        log = MemoryAccessLog(
            id=str(uuid.uuid4()),
            memory_id=mem.id,
            accessor_kind="agent",
            accessor_id=user.id,
            attempt_id=None,
            purpose="context_retrieval",
        )
        db_session.add(log)
        await db_session.flush()

        # Verify
        result = await db_session.execute(
            select(MemoryAccessLog).where(MemoryAccessLog.memory_id == mem.id)
        )
        logs = result.scalars().all()
        assert len(logs) == 1
        assert logs[0].accessor_kind == "agent"
        assert logs[0].purpose == "context_retrieval"

    async def test_memory_state_transitions(self, db_session: AsyncSession, user_and_org, project):
        """Test memory state transitions."""
        user, org = user_and_org

        mem = MemoryRecord(
            id=str(uuid.uuid4()),
            org_id=org.id,
            project_id=project.id,
            layer=MemoryLayer.PROJECT,
            kind=MemoryKind.FACT,
            body="Test fact",
            state=MemoryState.CANDIDATE,
            origin=MemoryOrigin.AGENT,
            confidence=MemoryConfidence.MEDIUM,
            sensitivity=MemorySensitivity.NORMAL,
            provenance={},
            created_by_kind="agent",
            created_by_id=user.id,
        )
        db_session.add(mem)
        await db_session.flush()

        # Transition to ACTIVE
        mem.state = MemoryState.ACTIVE
        await db_session.flush()

        # Transition to EXPIRED
        mem.state = MemoryState.EXPIRED
        await db_session.flush()

        # Verify final state
        result = await db_session.execute(select(MemoryRecord).where(MemoryRecord.id == mem.id))
        loaded = result.scalar_one()
        assert loaded.state == MemoryState.EXPIRED

    async def test_memory_supersedes_relationship(self, db_session: AsyncSession, user_and_org, project):
        """Test supersedes relationship for memory updates."""
        user, org = user_and_org

        # Original memory
        mem1 = MemoryRecord(
            id=str(uuid.uuid4()),
            org_id=org.id,
            project_id=project.id,
            layer=MemoryLayer.PROJECT,
            kind=MemoryKind.FACT,
            body="Old fact",
            state=MemoryState.ACTIVE,
            origin=MemoryOrigin.AGENT,
            confidence=MemoryConfidence.MEDIUM,
            sensitivity=MemorySensitivity.NORMAL,
            provenance={},
            current_version=1,
            created_by_kind="agent",
            created_by_id=user.id,
        )
        db_session.add(mem1)
        await db_session.flush()

        # New memory supersedes old
        mem2 = MemoryRecord(
            id=str(uuid.uuid4()),
            org_id=org.id,
            project_id=project.id,
            layer=MemoryLayer.PROJECT,
            kind=MemoryKind.FACT,
            body="Updated fact",
            state=MemoryState.ACTIVE,
            origin=MemoryOrigin.AGENT,
            confidence=MemoryConfidence.HIGH,
            sensitivity=MemorySensitivity.NORMAL,
            provenance={},
            current_version=1,
            supersedes_id=mem1.id,
            created_by_kind="agent",
            created_by_id=user.id,
        )
        db_session.add(mem2)
        await db_session.flush()

        # Verify relationship
        result = await db_session.execute(select(MemoryRecord).where(MemoryRecord.id == mem2.id))
        loaded = result.scalar_one()
        assert loaded.supersedes_id == mem1.id

        # Check superseded_by
        result = await db_session.execute(select(MemoryRecord).where(MemoryRecord.supersedes_id == mem1.id))
        superseded = result.scalars().all()
        assert len(superseded) == 1
        assert superseded[0].id == mem2.id


class TestDiagnosticModels:
    """Tests for Diagnostic system (doc 18)."""

    @pytest.fixture
    async def user_and_org(self, db_session: AsyncSession):
        org = Org(id=str(uuid.uuid4()), name="Test Org", slug="test-org-diag")
        db_session.add(org)

        user = User(
            id=str(uuid.uuid4()),
            email="test@example.com",
            password_hash="hash",
            is_active=True,
        )
        db_session.add(user)

        # Create membership to associate user with org
        membership = Membership(user_id=user.id, org_id=org.id, role="project_admin")
        db_session.add(membership)

        await db_session.flush()
        return user, org

    async def test_diagnostic_report_basic(self, db_session: AsyncSession, user_and_org):
        """Test basic diagnostic report creation."""
        user, org = user_and_org

        report = DiagnosticReport(
            id=str(uuid.uuid4()),
            org_id=org.id,
            project_id=None,
            subject_kind=DiagnosticSubjectKind.NODE_ATTEMPT,
            subject_id=str(uuid.uuid4()),
            trigger="attempt_failed",
            status=DiagnosticReportStatus.GENERATED,
            summary_user="The task failed due to a timeout.",
            summary_dev="Provider request timed out after 30s with no response.",
            rules_version="v1.2.0",
        )
        db_session.add(report)
        await db_session.flush()

        result = await db_session.execute(select(DiagnosticReport).where(DiagnosticReport.id == report.id))
        loaded = result.scalar_one()
        assert loaded.subject_kind == DiagnosticSubjectKind.NODE_ATTEMPT
        assert loaded.trigger == "attempt_failed"
        assert loaded.status == DiagnosticReportStatus.GENERATED
        assert loaded.rules_version == "v1.2.0"

    async def test_diagnostic_hypotheses(self, db_session: AsyncSession, user_and_org):
        """Test diagnostic hypotheses with confidence classes."""
        user, org = user_and_org

        report = DiagnosticReport(
            id=str(uuid.uuid4()),
            org_id=org.id,
            subject_kind=DiagnosticSubjectKind.TASK_RUN,
            subject_id=str(uuid.uuid4()),
            trigger="task_failed",
            status=DiagnosticReportStatus.GENERATED,
        )
        db_session.add(report)
        await db_session.flush()

        # Rule-generated confirmed hypothesis
        hyp1 = DiagnosticHypothesis(
            id=str(uuid.uuid4()),
            report_id=report.id,
            rank=1,
            statement="Provider API returned 429 rate limit errors",
            hypothesis_class=DiagnosticHypothesisClass.CONFIRMED,
            generated_by=DiagnosticHypothesisGeneratedBy.RULE,
            rule_id="rate_limit_detection",
            evidence=[{"type": "log", "content": "429 response received"}],
            missing_evidence=[],
            recommendation={"action": "retry_with_backoff", "delay": 60},
        )
        db_session.add(hyp1)
        await db_session.flush()

        # LLM-generated possible hypothesis
        hyp2 = DiagnosticHypothesis(
            id=str(uuid.uuid4()),
            report_id=report.id,
            rank=2,
            statement="Possible context overflow causing truncation",
            hypothesis_class=DiagnosticHypothesisClass.POSSIBLE,
            generated_by=DiagnosticHypothesisGeneratedBy.LLM,
            rule_id=None,
            evidence=[{"type": "metric", "content": "context_tokens > 90% limit"}],
            missing_evidence=[{"type": "log", "content": "truncation_warning"}],
            recommendation={"action": "reduce_context", "method": "summarize"},
        )
        db_session.add(hyp2)
        await db_session.flush()

        # Verify
        result = await db_session.execute(
            select(DiagnosticHypothesis).where(DiagnosticHypothesis.report_id == report.id)
            .order_by(DiagnosticHypothesis.rank)
        )
        hypotheses = result.scalars().all()
        assert len(hypotheses) == 2
        assert hypotheses[0].hypothesis_class == DiagnosticHypothesisClass.CONFIRMED
        assert hypotheses[0].generated_by == DiagnosticHypothesisGeneratedBy.RULE
        assert hypotheses[0].rule_id == "rate_limit_detection"
        assert len(hypotheses[0].evidence) == 1

        assert hypotheses[1].hypothesis_class == DiagnosticHypothesisClass.POSSIBLE
        assert hypotheses[1].generated_by == DiagnosticHypothesisGeneratedBy.LLM
        assert hypotheses[1].rule_id is None

    async def test_hypothesis_confirmed_requires_rule(self, db_session: AsyncSession, user_and_org):
        """Test that confirmed/likely hypotheses require rule and evidence."""
        user, org = user_and_org

        report = DiagnosticReport(
            id=str(uuid.uuid4()),
            org_id=org.id,
            subject_kind=DiagnosticSubjectKind.TASK_RUN,
            subject_id=str(uuid.uuid4()),
            trigger="task_failed",
        )
        db_session.add(report)
        await db_session.flush()

        # Try to create confirmed hypothesis without rule - should fail constraint
        hyp = DiagnosticHypothesis(
            id=str(uuid.uuid4()),
            report_id=report.id,
            rank=1,
            statement="Test hypothesis",
            hypothesis_class=DiagnosticHypothesisClass.CONFIRMED,
            generated_by=DiagnosticHypothesisGeneratedBy.LLM,  # Not rule!
            rule_id=None,
            evidence=[],
            missing_evidence=[],
        )
        db_session.add(hyp)

        # This should raise an integrity error due to check constraint
        with pytest.raises(Exception):  # IntegrityError
            await db_session.commit()

        await db_session.rollback()

    async def test_error_occurrence_aggregation(self, db_session: AsyncSession, user_and_org):
        """Test error occurrence aggregation."""
        user, org = user_and_org

        error = ErrorOccurrence(
            id=str(uuid.uuid4()),
            fingerprint=b"provider|rate_limited|api_client",
            first_seen=datetime.now(timezone.utc),
            last_seen=datetime.now(timezone.utc),
            count=5,
            sample_attempt_id=None,
            status=ErrorOccurrenceStatus.OPEN,
            error_class="provider",
            error_kind="rate_limited",
            module="api_client",
            normalized_message="Rate limit exceeded: 429 Too Many Requests",
            context_json={"provider": "openai", "retry_after": 60},
        )
        db_session.add(error)
        await db_session.flush()

        result = await db_session.execute(select(ErrorOccurrence).where(ErrorOccurrence.id == error.id))
        loaded = result.scalar_one()
        assert loaded.error_class == "provider"
        assert loaded.error_kind == "rate_limited"
        assert loaded.count == 5
        assert loaded.status == ErrorOccurrenceStatus.OPEN
        assert loaded.context_json["provider"] == "openai"

    async def test_error_occurrence_status_transitions(self, db_session: AsyncSession, user_and_org):
        """Test error occurrence status transitions."""
        user, org = user_and_org

        error = ErrorOccurrence(
            id=str(uuid.uuid4()),
            fingerprint=b"test|error|module",
            first_seen=datetime.now(timezone.utc),
            last_seen=datetime.now(timezone.utc),
            count=1,
            status=ErrorOccurrenceStatus.OPEN,
            error_class="test",
            error_kind="test_error",
            module="test_module",
            normalized_message="Test error message",
            context_json={},
        )
        db_session.add(error)
        await db_session.flush()

        # Transition to ACKNOWLEDGED
        error.status = ErrorOccurrenceStatus.ACKNOWLEDGED
        await db_session.flush()

        # Transition to RESOLVED
        error.status = ErrorOccurrenceStatus.RESOLVED
        await db_session.flush()

        result = await db_session.execute(select(ErrorOccurrence).where(ErrorOccurrence.id == error.id))
        loaded = result.scalar_one()
        assert loaded.status == ErrorOccurrenceStatus.RESOLVED

    async def test_error_occurrence_fingerprint_unique(self, db_session: AsyncSession, user_and_org):
        """Test fingerprint uniqueness constraint."""
        user, org = user_and_org

        fingerprint = b"provider|timeout|http_client"

        error1 = ErrorOccurrence(
            id=str(uuid.uuid4()),
            fingerprint=fingerprint,
            first_seen=datetime.now(timezone.utc),
            last_seen=datetime.now(timezone.utc),
            count=1,
            status=ErrorOccurrenceStatus.OPEN,
            error_class="provider",
            error_kind="timeout",
            module="http_client",
            normalized_message="Request timeout",
            context_json={},
        )
        db_session.add(error1)
        await db_session.flush()

        # Try to insert duplicate fingerprint
        error2 = ErrorOccurrence(
            id=str(uuid.uuid4()),
            fingerprint=fingerprint,
            first_seen=datetime.now(timezone.utc),
            last_seen=datetime.now(timezone.utc),
            count=1,
            status=ErrorOccurrenceStatus.OPEN,
            error_class="provider",
            error_kind="timeout",
            module="http_client",
            normalized_message="Request timeout",
            context_json={},
        )
        db_session.add(error2)

        with pytest.raises(Exception):  # IntegrityError
            await db_session.commit()

        await db_session.rollback()


class TestObservabilityEnums:
    """Tests for Observability enums (doc 24)."""

    def test_memory_enums(self):
        """Test memory enum values."""
        assert MemoryLayer.SESSION == "session"
        assert MemoryLayer.PROJECT == "project"
        assert MemoryLayer.USER == "user"
        assert MemoryLayer.TEAM == "team"

        assert MemoryKind.FACT == "fact"
        assert MemoryKind.DECISION == "decision"
        assert MemoryKind.PREFERENCE == "preference"
        assert MemoryKind.SUMMARY == "summary"
        assert MemoryKind.CONSTRAINT == "constraint"
        assert MemoryKind.OBSERVATION == "observation"
        assert MemoryKind.VERIFIED_FACT == "verified_fact"

        assert MemoryState.CANDIDATE == "candidate"
        assert MemoryState.ACTIVE == "active"
        assert MemoryState.REJECTED == "rejected"
        assert MemoryState.EXPIRED == "expired"
        assert MemoryState.DELETED == "deleted"

        assert MemoryOrigin.HUMAN == "human"
        assert MemoryOrigin.AGENT == "agent"
        assert MemoryOrigin.SYSTEM_SUMMARY == "system_summary"

        assert MemoryConfidence.LOW == "low"
        assert MemoryConfidence.MEDIUM == "medium"
        assert MemoryConfidence.HIGH == "high"

        assert MemorySensitivity.NORMAL == "normal"
        assert MemorySensitivity.SENSITIVE == "sensitive"

    def test_diagnostic_enums(self):
        """Test diagnostic enum values."""
        assert DiagnosticSubjectKind.TASK_RUN == "task_run"
        assert DiagnosticSubjectKind.NODE_ATTEMPT == "node_attempt"
        assert DiagnosticSubjectKind.PROVIDER == "provider"
        assert DiagnosticSubjectKind.WORKER == "worker"
        assert DiagnosticSubjectKind.SYSTEM == "system"

        assert DiagnosticReportStatus.GENERATED == "generated"
        assert DiagnosticReportStatus.REVIEWED == "reviewed"

        assert DiagnosticHypothesisClass.CONFIRMED == "confirmed"
        assert DiagnosticHypothesisClass.LIKELY == "likely"
        assert DiagnosticHypothesisClass.POSSIBLE == "possible"
        assert DiagnosticHypothesisClass.UNKNOWN == "unknown"

        assert DiagnosticHypothesisGeneratedBy.RULE == "rule"
        assert DiagnosticHypothesisGeneratedBy.LLM == "llm"

        assert ErrorOccurrenceStatus.OPEN == "open"
        assert ErrorOccurrenceStatus.ACKNOWLEDGED == "acknowledged"
        assert ErrorOccurrenceStatus.RESOLVED == "resolved"