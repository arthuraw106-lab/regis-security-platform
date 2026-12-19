"""SQLAlchemy models (doc 07, doc 12).

Core tables: users, projects, project_members, api_keys, idempotency_keys, audit_log.
All tables have created_at/updated_at. UUIDv7 PKs.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Any

from sqlalchemy import (
    DateTime,
    Enum as SQLEnum,
    ForeignKey,
    Index,
    String,
    Text as TextType,
    UniqueConstraint,
    CheckConstraint,
    func,
    text as sa_text,
)
from sqlalchemy import DECIMAL
from decimal import Decimal
from typing import Callable


def enum_values(enum_cls: type[StrEnum]) -> list[str]:
    """Extract values from a StrEnum class for SQLAlchemy."""
    return [e.value for e in enum_cls]
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from pgvector.sqlalchemy import Vector as PG_VECTOR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from regis.core.ids import new_id as uuidv7_str
from regis.db.session import Base

# Type aliases for common columns
UUID7PK = Annotated[str, mapped_column(PG_UUID(as_uuid=False), primary_key=True, default=uuidv7_str)]
UUID7FK = Annotated[str, mapped_column(PG_UUID(as_uuid=False), ForeignKey("users.id", ondelete="CASCADE"))]
ProjectFK = Annotated[str, mapped_column(PG_UUID(as_uuid=False), ForeignKey("projects.id", ondelete="CASCADE"))]
OrgFK = Annotated[str, mapped_column(PG_UUID(as_uuid=False), ForeignKey("organizations.id", ondelete="CASCADE"))]
CreatedAt = Annotated[datetime, mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)]
UpdatedAt = Annotated[datetime, mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)]


class TimestampMixin:
    """Mixin for created_at/updated_at columns."""

    created_at: Mapped[CreatedAt]
    updated_at: Mapped[UpdatedAt]


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[UUID7PK]
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str | None] = mapped_column(String(200))
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)
    is_superuser: Mapped[bool] = mapped_column(default=False, nullable=False)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    
    # MFA/TOTP
    mfa_totp_secret_enc: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    locale: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)
    failed_logins: Mapped[int] = mapped_column(default=0, nullable=False)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Relationships
    projects: Mapped[list[ProjectMember]] = relationship(back_populates="user", cascade="all, delete-orphan")
    api_keys: Mapped[list[ApiKey]] = relationship(back_populates="user", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<User {self.email}>"


# ============================================================================
# P0: Organization, Membership, RolePermission, Session Models
# ============================================================================

class Organization(Base, TimestampMixin):
    """Organization (tenant) model."""

    __tablename__ = "organizations"

    id: Mapped[UUID7PK]
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    settings: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False, index=True)

    # Relationships
    projects: Mapped[list[Project]] = relationship(back_populates="organization", cascade="all, delete-orphan")
    memberships: Mapped[list["Membership"]] = relationship(back_populates="organization", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Organization {self.slug}>"


class Membership(Base, TimestampMixin):
    """Organization membership (org-level roles)."""

    __tablename__ = "memberships"

    id: Mapped[UUID7PK]
    org_id: Mapped[OrgFK]
    user_id: Mapped[UUID7FK] = mapped_column(index=True)
    role: Mapped[str] = mapped_column(String(50), nullable=False)

    # Relationships
    organization: Mapped[Organization] = relationship(back_populates="memberships")
    user: Mapped[User] = relationship()

    __table_args__ = (
        UniqueConstraint("org_id", "user_id", name="uq_membership_org_user"),
        Index("ix_memberships_org_role", "org_id", "role"),
    )

    def __repr__(self) -> str:
        return f"<Membership org={self.org_id} user={self.user_id} role={self.role}>"


class RolePermission(Base):
    """Static role-to-permission mapping (seeded + overridable)."""

    __tablename__ = "role_permissions"

    role: Mapped[str] = mapped_column(String(50), primary_key=True)
    permission: Mapped[str] = mapped_column(String(100), primary_key=True)

    def __repr__(self) -> str:
        return f"<RolePermission {self.role} -> {self.permission}>"


class Session(Base):
    """Server-side session with token hash."""

    __tablename__ = "sessions"

    id: Mapped[UUID7PK]
    user_id: Mapped[UUID7FK] = mapped_column(index=True)
    token_hash: Mapped[bytes] = mapped_column(unique=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    ip: Mapped[str | None] = mapped_column(nullable=True)
    user_agent: Mapped[str | None] = mapped_column(TextType, nullable=True)
    mfa_verified: Mapped[bool] = mapped_column(default=False, nullable=False)

    # Relationships
    user: Mapped[User] = relationship()

    __table_args__ = (Index("ix_sessions_user_expires", "user_id", "expires_at"),)

    def __repr__(self) -> str:
        return f"<Session {self.id} user={self.user_id} expires={self.expires_at}>"


class Project(Base, TimestampMixin):
    __tablename__ = "projects"

    id: Mapped[UUID7PK]
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(TextType)
    budget_usd: Mapped[float | None] = mapped_column(nullable=True)
    budget_used_usd: Mapped[float] = mapped_column(default=0.0, nullable=False)
    settings: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)
    owner_id: Mapped[UUID7FK]
    org_id: Mapped[OrgFK | None]

    # Relationships
    members: Mapped[list[ProjectMember]] = relationship(back_populates="project", cascade="all, delete-orphan")
    api_keys: Mapped[list[ApiKey]] = relationship(back_populates="project", cascade="all, delete-orphan")
    organization: Mapped["Organization | None"] = relationship()

    __table_args__ = (
        Index("ix_projects_slug_active", "slug", "is_active"),
        Index("ix_projects_org_slug", "org_id", "slug", unique=True),
    )

    def __repr__(self) -> str:
        return f"<Project {self.slug}>"


class ProjectMember(Base, TimestampMixin):
    __tablename__ = "project_members"

    id: Mapped[UUID7PK]
    project_id: Mapped[ProjectFK]
    user_id: Mapped[UUID7FK]
    role: Mapped[str] = mapped_column(String(50), nullable=False, default="member")
    scopes: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)

    # Relationships
    project: Mapped[Project] = relationship(back_populates="members")
    user: Mapped[User] = relationship(back_populates="projects")

    __table_args__ = (
        UniqueConstraint("project_id", "user_id", name="uq_project_member"),
        Index("ix_project_members_project_role", "project_id", "role"),
    )

    def __repr__(self) -> str:
        return f"<ProjectMember project={self.project_id} user={self.user_id} role={self.role}>"


class ApiKey(Base, TimestampMixin):
    __tablename__ = "api_keys"

    id: Mapped[UUID7PK]
    project_id: Mapped[ProjectFK]
    user_id: Mapped[UUID7FK]
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    prefix: Mapped[str] = mapped_column(String(20), nullable=False)
    key_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    scopes: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)

    # Relationships
    project: Mapped[Project] = relationship(back_populates="api_keys")
    user: Mapped[User] = relationship(back_populates="api_keys")

    __table_args__ = (Index("ix_api_keys_project_active", "project_id", "is_active"),)

    def __repr__(self) -> str:
        return f"<ApiKey {self.prefix}*** project={self.project_id}>"


class IdempotencyKey(Base):
    __tablename__ = "idempotency_keys"

    id: Mapped[UUID7PK]
    key_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    project_id: Mapped[ProjectFK]
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status_code: Mapped[int] = mapped_column(nullable=False)
    response_body: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    created_at: Mapped[CreatedAt]
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)

    __table_args__ = (
        UniqueConstraint("project_id", "key_hash", name="uq_idempotency_project_key"),
        Index("ix_idempotency_expires", "expires_at"),
    )

    def __repr__(self) -> str:
        return f"<IdempotencyKey project={self.project_id} hash={self.key_hash[:8]}>"


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[UUID7PK]
    project_id: Mapped[ProjectFK | None] = mapped_column(PG_UUID(as_uuid=False), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True)
    user_id: Mapped[UUID7FK | None] = mapped_column(PG_UUID(as_uuid=False), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    resource_type: Mapped[str | None] = mapped_column(String(100))
    resource_id: Mapped[str | None] = mapped_column(String(100))
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    ip_address: Mapped[str | None] = mapped_column(String(45))
    user_agent: Mapped[str | None] = mapped_column(TextType)
    created_at: Mapped[CreatedAt]

    __table_args__ = (
        Index("ix_audit_log_project_created", "project_id", "created_at"),
        Index("ix_audit_log_action_created", "action", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<AuditLog {self.action} project={self.project_id}>"


class ScopeStatus(StrEnum):
    """Scope approval status."""

    DRAFT = "draft"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPIRED = "expired"
    SUPERSEDED = "superseded"


class ApprovalStatus(StrEnum):
    """Approval request status."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPIRED = "expired"
    CONSUMED = "consumed"
    SUPERSEDED = "superseded"


class ProjectScope(Base, TimestampMixin):
    """Project scope definition with versioning and approval workflow."""

    __tablename__ = "project_scopes"

    id: Mapped[UUID7PK]
    project_id: Mapped[ProjectFK] = mapped_column(index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    version: Mapped[int] = mapped_column(default=1, nullable=False)
    description: Mapped[str | None] = mapped_column(TextType)
    scope_definition: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    status: Mapped[ScopeStatus] = mapped_column(
        SQLEnum(ScopeStatus, values_callable=enum_values), default=ScopeStatus.DRAFT, nullable=False, index=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approved_by: Mapped[str | None] = mapped_column(PG_UUID(as_uuid=False), ForeignKey("users.id", ondelete="SET NULL"))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    superseded_by: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("project_scopes.id", ondelete="SET NULL"), nullable=True
    )

    # Relationships
    project: Mapped[Project] = relationship()
    approver: Mapped[User | None] = relationship()
    superseding_scope: Mapped["ProjectScope | None"] = relationship(
        remote_side=lambda: ProjectScope.id, backref="superseded_scope"
    )

    __table_args__ = (
        UniqueConstraint("project_id", "name", "version", name="uq_project_scope_version"),
        Index("ix_project_scopes_project_status", "project_id", "status"),
        Index("ix_project_scopes_expires", "expires_at"),
    )

    def __repr__(self) -> str:
        return f"<ProjectScope {self.project_id} {self.name} v{self.version} {self.status}>"


class ApprovalRequest(Base, TimestampMixin):
    """Approval request with hash binding, supersede, and consume semantics."""

    __tablename__ = "approval_requests"

    id: Mapped[UUID7PK]
    project_id: Mapped[ProjectFK] = mapped_column(index=True)
    scope_id: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("project_scopes.id", ondelete="SET NULL"), index=True
    )
    requested_by: Mapped[str] = mapped_column(PG_UUID(as_uuid=False), ForeignKey("users.id", ondelete="CASCADE"))
    approved_by: Mapped[str | None] = mapped_column(PG_UUID(as_uuid=False), ForeignKey("users.id", ondelete="SET NULL"))

    # Request details
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(TextType)
    action_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)  # SHA256 of action details
    policy_ref: Mapped[str | None] = mapped_column(String(100))  # Reference to approval policy
    request_metadata: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)

    # Status and lifecycle
    status: Mapped[ApprovalStatus] = mapped_column(
        SQLEnum(ApprovalStatus, values_callable=enum_values), default=ApprovalStatus.PENDING, nullable=False, index=True
    )
    decision_reason: Mapped[str | None] = mapped_column(TextType)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Expiry and supersession
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    superseded_by: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("approval_requests.id", ondelete="SET NULL"), nullable=True
    )
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Relationships
    project: Mapped[Project] = relationship()
    requester: Mapped[User] = relationship(foreign_keys=[requested_by])
    approver: Mapped[User | None] = relationship(foreign_keys=[approved_by])
    scope: Mapped[ProjectScope | None] = relationship()
    superseding_request: Mapped["ApprovalRequest | None"] = relationship(
        remote_side=lambda: ApprovalRequest.id, backref="superseded_request"
    )

    __table_args__ = (
        Index("ix_approval_requests_project_status", "project_id", "status"),
    )

    def __repr__(self) -> str:
        return f"<ApprovalRequest {self.id} {self.status} hash={self.action_hash[:8]}>"


class AuditVerification(Base, TimestampMixin):
    """Audit log verification job tracking."""

    __tablename__ = "audit_verifications"

    id: Mapped[UUID7PK]
    project_id: Mapped[ProjectFK | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("projects.id", ondelete="SET NULL"), index=True
    )
    verification_type: Mapped[str] = mapped_column(String(50), nullable=False)  # full, incremental, sample
    status: Mapped[str] = mapped_column(String(50), default="pending", index=True)  # pending, running, completed, failed
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    logs_checked: Mapped[int] = mapped_column(default=0)
    logs_verified: Mapped[int] = mapped_column(default=0)
    logs_failed: Mapped[int] = mapped_column(default=0)
    error_details: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    triggered_by: Mapped[str | None] = mapped_column(PG_UUID(as_uuid=False), ForeignKey("users.id", ondelete="SET NULL"))

    __table_args__ = (
        Index("ix_audit_verifications_project_status", "project_id", "status"),
        Index("ix_audit_verifications_completed", "completed_at"),
    )

    def __repr__(self) -> str:
        return f"<AuditVerification {self.id} {self.verification_type} {self.status}>"


class NotificationType(StrEnum):
    """Notification type enum."""

    INFO = "info"
    SUCCESS = "success"
    WARNING = "warning"
    ERROR = "error"
    APPROVAL_REQUESTED = "approval_requested"
    APPROVAL_DECIDED = "approval_decided"
    SCOPE_EXPIRING = "scope_expiring"
    BUDGET_WARNING = "budget_warning"
    SYSTEM = "system"


class Notification(Base, TimestampMixin):
    """In-app notification for users."""

    __tablename__ = "notifications"

    id: Mapped[UUID7PK]
    user_id: Mapped[UUID7FK] = mapped_column(index=True)
    project_id: Mapped[ProjectFK | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    type: Mapped[NotificationType] = mapped_column(
        SQLEnum(NotificationType, values_callable=enum_values), default=NotificationType.INFO, nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(TextType, nullable=False)
    data: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    is_read: Mapped[bool] = mapped_column(default=False, nullable=False, index=True)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Relationships
    user: Mapped[User] = relationship()
    project: Mapped[Project | None] = relationship()

    __table_args__ = (
        Index("ix_notifications_user_read_created", "user_id", "is_read", "created_at"),
        Index("ix_notifications_project_created", "project_id", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<Notification {self.id} user={self.user_id} type={self.type} read={self.is_read}>"


class ProviderCredential(Base, TimestampMixin):
    """Encrypted provider API credentials per project."""

    __tablename__ = "provider_credentials"

    id: Mapped[UUID7PK]
    project_id: Mapped[ProjectFK] = mapped_column(index=True)
    provider_id: Mapped[str] = mapped_column(String(100), index=True)
    # Encrypted credential envelope stored as JSONB
    encrypted_credential: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    # Optional: label for multiple credentials per provider
    label: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # Relationships
    project: Mapped[Project] = relationship()
    provider: Mapped["ModelProvider"] = relationship(
        back_populates="credentials",
        primaryjoin="and_(ProviderCredential.project_id==ModelProvider.project_id, ProviderCredential.provider_id==ModelProvider.provider_id)",
        foreign_keys="[ProviderCredential.project_id, ProviderCredential.provider_id]",
        viewonly=True,
    )

    __table_args__ = (
        UniqueConstraint("project_id", "provider_id", "label", name="uq_provider_credential"),
        Index("ix_provider_credentials_project_provider", "project_id", "provider_id"),
    )

    def __repr__(self) -> str:
        return f"<ProviderCredential {self.id} project={self.project_id} provider={self.provider_id}>"


class SkillStatus(StrEnum):
    """Skill status."""

    DRAFT = "draft"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    DEPRECATED = "deprecated"


class SkillCategory(StrEnum):
    """Skill category."""

    REPO = "repo"
    KNOWLEDGE = "knowledge"
    FINDING = "finding"
    MEMORY = "memory"
    ANALYZER = "analyzer"
    CUSTOM = "custom"


class Skill(Base, TimestampMixin):
    """Skill definition with versioning and approval."""

    __tablename__ = "skills"

    id: Mapped[UUID7PK]
    project_id: Mapped[ProjectFK] = mapped_column(index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    version: Mapped[str] = mapped_column(String(50), nullable=False)  # semver
    category: Mapped[SkillCategory] = mapped_column(
        SQLEnum(SkillCategory, values_callable=enum_values), default=SkillCategory.CUSTOM, nullable=False, index=True
    )
    description: Mapped[str | None] = mapped_column(TextType)
    # Skill manifest as JSONB (parameters, returns, examples, etc.)
    manifest: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    # Source code or reference
    source_code: Mapped[str | None] = mapped_column(TextType)
    source_url: Mapped[str | None] = mapped_column(String(500))
    # Status and lifecycle
    status: Mapped[SkillStatus] = mapped_column(
        SQLEnum(SkillStatus, values_callable=enum_values), default=SkillStatus.DRAFT, nullable=False, index=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approved_by: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("users.id", ondelete="SET NULL")
    )
    # Approval policy reference
    approval_policy: Mapped[str | None] = mapped_column(String(100))
    # Deprecation
    deprecated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deprecated_by: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("users.id", ondelete="SET NULL")
    )
    deprecation_reason: Mapped[str | None] = mapped_column(TextType)

    # Relationships
    project: Mapped[Project] = relationship()
    approver: Mapped[User | None] = relationship(foreign_keys=[approved_by])
    deprecator: Mapped[User | None] = relationship(foreign_keys=[deprecated_by])

    __table_args__ = (
        UniqueConstraint("project_id", "name", "version", name="uq_skill_version"),
        Index("ix_skills_project_status", "project_id", "status"),
        Index("ix_skills_category_status", "category", "status"),
    )

    def __repr__(self) -> str:
        return f"<Skill {self.project_id} {self.name} v{self.version} {self.status}>"


class ToolInvocationStatus(StrEnum):
    """Tool invocation status."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMEOUT = "timeout"


class ToolInvocation(Base, TimestampMixin):
    """Tool invocation tracking for audit and debugging."""

    __tablename__ = "tool_invocations"

    id: Mapped[UUID7PK]
    project_id: Mapped[ProjectFK] = mapped_column(index=True)
    task_run_id: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), nullable=True, index=True
    )
    attempt_id: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), nullable=True, index=True
    )
    skill_id: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("skills.id", ondelete="SET NULL"), nullable=True, index=True
    )
    skill_name: Mapped[str] = mapped_column(String(100), nullable=False)
    skill_version: Mapped[str] = mapped_column(String(50), nullable=False)
    # Input parameters
    input_params: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    # Output result
    output_result: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    # Error info
    error: Mapped[str | None] = mapped_column(TextType)
    # Status and timing
    status: Mapped[ToolInvocationStatus] = mapped_column(
        SQLEnum(ToolInvocationStatus, values_callable=enum_values), default=ToolInvocationStatus.PENDING, nullable=False, index=True
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    duration_ms: Mapped[int | None] = mapped_column(nullable=True)
    # Execution metadata
    executor: Mapped[str | None] = mapped_column(String(100))  # hermes, local, sandbox
    sandbox_id: Mapped[str | None] = mapped_column(String(100))
    mcp_token_id: Mapped[str | None] = mapped_column(String(100))

    # Relationships
    project: Mapped[Project] = relationship()
    skill: Mapped[Skill | None] = relationship()

    __table_args__ = (
        Index("ix_tool_invocations_project_status", "project_id", "status"),
        Index("ix_tool_invocations_task_run", "task_run_id"),
        Index("ix_tool_invocations_attempt", "attempt_id"),
        Index("ix_tool_invocations_skill", "skill_name", "skill_version"),
    )

    def __repr__(self) -> str:
        return f"<ToolInvocation {self.id} {self.skill_name} v{self.skill_version} {self.status}>"


# ============================================================================
# Execution / Orchestration Models (P4)
# ============================================================================

class TaskStatus(StrEnum):
    """Task lifecycle status."""

    DRAFT = "draft"
    READY = "ready"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TaskRunStatus(StrEnum):
    """Task run lifecycle status."""

    PENDING = "pending"
    QUEUED = "queued"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    NEEDS_APPROVAL = "needs_approval"


class NodeStatus(StrEnum):
    """Plan node status."""

    PENDING = "pending"
    WAITING = "waiting"  # waiting for dependencies
    SCHEDULED = "scheduled"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    SKIPPED = "skipped"


class AttemptStatus(StrEnum):
    """Attempt status."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMEOUT = "timeout"


class EventType(StrEnum):
    """Event types for outbox and realtime."""

    TASK_CREATED = "task.created"
    TASK_UPDATED = "task.updated"
    TASK_DELETED = "task.deleted"
    TASK_RUN_CREATED = "task_run.created"
    TASK_RUN_STARTED = "task_run.started"
    TASK_RUN_COMPLETED = "task_run.completed"
    TASK_RUN_FAILED = "task_run.failed"
    TASK_RUN_CANCELLED = "task_run.cancelled"
    TASK_RUN_PAUSED = "task_run.paused"
    TASK_RUN_RESUMED = "task_run.resumed"
    NODE_STARTED = "node.started"
    NODE_COMPLETED = "node.completed"
    NODE_FAILED = "node.failed"
    ATTEMPT_STARTED = "attempt.started"
    ATTEMPT_COMPLETED = "attempt.completed"
    ATTEMPT_FAILED = "attempt.failed"
    APPROVAL_NEEDED = "approval.needed"
    APPROVAL_GRANTED = "approval.granted"
    APPROVAL_DENIED = "approval.denied"


class Task(Base, TimestampMixin):
    """Task definition - a reusable workflow template."""

    __tablename__ = "tasks"

    id: Mapped[UUID7PK]
    project_id: Mapped[ProjectFK] = mapped_column(index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(TextType)
    # Plan definition as JSON (nodes, edges, parameters)
    plan: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    # Default parameters for the task
    default_params: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    # Required approval policy for execution
    approval_policy: Mapped[str | None] = mapped_column(String(100))
    # Version for optimistic locking
    version: Mapped[int] = mapped_column(default=1, nullable=False)
    status: Mapped[TaskStatus] = mapped_column(
        SQLEnum(TaskStatus, values_callable=enum_values), default=TaskStatus.DRAFT, nullable=False, index=True
    )
    # Tags for categorization
    tags: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)

    # Relationships
    project: Mapped[Project] = relationship()
    runs: Mapped[list["TaskRun"]] = relationship(back_populates="task", cascade="all, delete-orphan")

    __table_args__ = (
        UniqueConstraint("project_id", "name", name="uq_task_name"),
        Index("ix_tasks_project_status", "project_id", "status"),
    )

    def __repr__(self) -> str:
        return f"<Task {self.project_id} {self.name} v{self.version} {self.status}>"


class TaskRun(Base, TimestampMixin):
    """Task run instance - an execution of a task."""

    __tablename__ = "task_runs"

    id: Mapped[UUID7PK]
    project_id: Mapped[ProjectFK] = mapped_column(index=True)
    task_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("tasks.id", ondelete="CASCADE"), index=True
    )
    # Input parameters for this run (merged with task defaults)
    input_params: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    # Runtime context (env vars, secrets refs, etc.)
    context: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    # Current plan snapshot (for reproducibility)
    plan_snapshot: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    # Status
    status: Mapped[TaskRunStatus] = mapped_column(
        SQLEnum(TaskRunStatus, values_callable=enum_values), default=TaskRunStatus.PENDING, nullable=False, index=True
    )
    # Error information
    error: Mapped[str | None] = mapped_column(TextType)
    # Timing
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Budget tracking
    budget_usd: Mapped[float | None] = mapped_column(nullable=True)
    budget_used_usd: Mapped[float] = mapped_column(default=0.0, nullable=False)
    # Idempotency key for exactly-once semantics
    idempotency_key: Mapped[str | None] = mapped_column(String(100), index=True)
    # Trigger info
    triggered_by: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("users.id", ondelete="SET NULL")
    )
    trigger_type: Mapped[str | None] = mapped_column(String(50))  # manual, scheduled, webhook, api
    # General metadata (for scheduler lease info, etc.)
    run_metadata: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)

    # Relationships
    project: Mapped[Project] = relationship()
    task: Mapped[Task] = relationship(back_populates="runs")
    nodes: Mapped[list["PlanNode"]] = relationship(back_populates="task_run", cascade="all, delete-orphan")
    attempts: Mapped[list["Attempt"]] = relationship(back_populates="task_run", cascade="all, delete-orphan")
    events: Mapped[list["ExecutionEvent"]] = relationship(back_populates="task_run", cascade="all, delete-orphan")
    triggerer: Mapped[User | None] = relationship()

    __table_args__ = (
        Index("ix_task_runs_project_status", "project_id", "status"),
        Index("ix_task_runs_task_status", "task_id", "status"),
        Index("ix_task_runs_idempotency", "idempotency_key"),
        Index("ix_task_runs_started", "started_at"),
    )

    def __repr__(self) -> str:
        return f"<TaskRun {self.id} task={self.task_id} {self.status}>"


class PlanNode(Base, TimestampMixin):
    """Plan node - a step in the execution graph."""

    __tablename__ = "plan_nodes"

    id: Mapped[UUID7PK]
    project_id: Mapped[ProjectFK] = mapped_column(index=True)
    task_run_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("task_runs.id", ondelete="CASCADE"), index=True
    )
    # Node identifier within the plan
    node_id: Mapped[str] = mapped_column(String(100), nullable=False)
    # Node type: skill, verification, aggregation, conditional, parallel
    node_type: Mapped[str] = mapped_column(String(50), nullable=False, default="skill")
    # Skill reference (for skill nodes)
    skill_name: Mapped[str | None] = mapped_column(String(100))
    skill_version: Mapped[str | None] = mapped_column(String(50))
    # Node parameters (merged with task input)
    params: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    # Dependencies (node_ids that must complete first)
    depends_on: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    # Retry policy
    max_retries: Mapped[int] = mapped_column(default=0)
    retry_delay_ms: Mapped[int] = mapped_column(default=1000)
    # Timeout
    timeout_ms: Mapped[int] = mapped_column(default=300000)
    # Status
    status: Mapped[NodeStatus] = mapped_column(
        SQLEnum(NodeStatus, values_callable=enum_values), default=NodeStatus.PENDING, nullable=False, index=True
    )
    # Result/output
    output: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    # Error info
    error: Mapped[str | None] = mapped_column(TextType)
    # Timing
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Attempt count
    attempt_count: Mapped[int] = mapped_column(default=0)

    # Relationships
    project: Mapped[Project] = relationship()
    task_run: Mapped[TaskRun] = relationship(back_populates="nodes")
    attempts: Mapped[list["Attempt"]] = relationship(back_populates="node", cascade="all, delete-orphan")

    __table_args__ = (
        UniqueConstraint("task_run_id", "node_id", name="uq_plan_node"),
        Index("ix_plan_nodes_task_run_status", "task_run_id", "status"),
    )

    def __repr__(self) -> str:
        return f"<PlanNode {self.task_run_id} {self.node_id} {self.status}>"


class Attempt(Base, TimestampMixin):
    """Attempt - a single execution attempt of a node."""

    __tablename__ = "attempts"

    id: Mapped[UUID7PK]
    project_id: Mapped[ProjectFK] = mapped_column(index=True)
    task_run_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("task_runs.id", ondelete="CASCADE"), index=True
    )
    node_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("plan_nodes.id", ondelete="CASCADE"), index=True
    )
    # Attempt number (1-based)
    attempt_number: Mapped[int] = mapped_column(default=1, nullable=False)
    # Status
    status: Mapped[AttemptStatus] = mapped_column(
        SQLEnum(AttemptStatus, values_callable=enum_values), default=AttemptStatus.PENDING, nullable=False, index=True
    )
    # Input parameters for this attempt
    input_params: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    # Output result
    output: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    # Error info
    error: Mapped[str | None] = mapped_column(TextType)
    # Timing
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    duration_ms: Mapped[int | None] = mapped_column(nullable=True)
    # Execution metadata
    executor: Mapped[str | None] = mapped_column(String(100))  # hermes, local, sandbox
    mcp_token_id: Mapped[str | None] = mapped_column(String(100))
    sandbox_id: Mapped[str | None] = mapped_column(String(100))

    # Relationships
    project: Mapped[Project] = relationship()
    task_run: Mapped[TaskRun] = relationship(back_populates="attempts")
    node: Mapped[PlanNode] = relationship(back_populates="attempts")

    __table_args__ = (
        UniqueConstraint("node_id", "attempt_number", name="uq_attempt_number"),
        Index("ix_attempts_task_run_status", "task_run_id", "status"),
        Index("ix_attempts_node_status", "node_id", "status"),
    )

    def __repr__(self) -> str:
        return f"<Attempt {self.id} node={self.node_id} #{self.attempt_number} {self.status}>"


class ExecutionEvent(Base, TimestampMixin):
    """Event log for task execution (audit + realtime)."""

    __tablename__ = "execution_events"

    id: Mapped[UUID7PK]
    project_id: Mapped[ProjectFK] = mapped_column(index=True)
    task_run_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("task_runs.id", ondelete="CASCADE"), index=True
    )
    # Event type
    event_type: Mapped[EventType] = mapped_column(
        SQLEnum(EventType, values_callable=enum_values), nullable=False, index=True
    )
    # Node/attempt reference (optional)
    node_id: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("plan_nodes.id", ondelete="SET NULL"), nullable=True, index=True
    )
    attempt_id: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("attempts.id", ondelete="SET NULL"), nullable=True, index=True
    )
    # Event payload
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    # Sequence number for ordering within task_run
    sequence: Mapped[int] = mapped_column(nullable=False)

    # Relationships
    project: Mapped[Project] = relationship()
    task_run: Mapped[TaskRun] = relationship(back_populates="events")
    node: Mapped[PlanNode | None] = relationship()
    attempt: Mapped[Attempt | None] = relationship()

    __table_args__ = (
        UniqueConstraint("task_run_id", "sequence", name="uq_execution_event_seq"),
        Index("ix_execution_events_task_run_type", "task_run_id", "event_type"),
        Index("ix_execution_events_created", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<ExecutionEvent {self.task_run_id} #{self.sequence} {self.event_type}>"


class Webhook(Base, TimestampMixin):
    """Webhook endpoint for event notifications."""

    __tablename__ = "webhooks"

    id: Mapped[UUID7PK]
    project_id: Mapped[ProjectFK] = mapped_column(index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    url: Mapped[str] = mapped_column(TextType, nullable=False)
    secret: Mapped[str | None] = mapped_column(String(500), nullable=True)  # HMAC secret for signature verification
    # Event filter - empty or ["*"] means all events
    events: Mapped[list[str] | None] = mapped_column(JSONB, nullable=True)
    # Status
    active: Mapped[bool] = mapped_column(default=True, nullable=False)
    # Metadata
    description: Mapped[str | None] = mapped_column(TextType)
    # Delivery stats
    last_delivery_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_delivery_status: Mapped[int | None] = mapped_column()
    failure_count: Mapped[int] = mapped_column(default=0)

    __table_args__ = (
        Index("ix_webhooks_project_active", "project_id", "active"),
    )

    def __repr__(self) -> str:
        return f"<Webhook {self.id} {self.name} -> {self.url[:50]}>"


class OutboxEvent(Base, TimestampMixin):
    """Outbox table for reliable event publishing (transactional outbox pattern)."""

    __tablename__ = "outbox_events"

    id: Mapped[UUID7PK]
    project_id: Mapped[ProjectFK] = mapped_column(index=True)
    # Aggregate reference
    aggregate_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)  # task, task_run, etc.
    aggregate_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    # Event type
    event_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    # Event payload
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    # Metadata
    headers: Mapped[dict[str, str]] = mapped_column(JSONB, default=dict, nullable=False)
    # Status
    published: Mapped[bool] = mapped_column(default=False, nullable=False, index=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Retry tracking
    retry_count: Mapped[int] = mapped_column(default=0)
    last_error: Mapped[str | None] = mapped_column(TextType)

    __table_args__ = (
        Index("ix_outbox_events_unpublished", "published", "created_at"),
        Index("ix_outbox_events_aggregate", "aggregate_type", "aggregate_id"),
    )

    def __repr__(self) -> str:
        return f"<OutboxEvent {self.id} {self.aggregate_type}:{self.aggregate_id} {self.event_type} published={self.published}>"


class AgentStatus(StrEnum):
    """Agent lifecycle status."""

    DRAFT = "draft"
    ACTIVE = "active"
    RETIRED = "retired"


class AgentVersionStatus(StrEnum):
    """Agent version lifecycle status."""

    DRAFT = "draft"
    VALIDATING = "validating"
    VALID = "valid"
    INVALID = "invalid"
    APPROVED = "approved"
    RETIRED = "retired"


class Agent(Base, TimestampMixin):
    """Agent definition."""

    __tablename__ = "agents"

    id: Mapped[UUID7PK]
    project_id: Mapped[ProjectFK] = mapped_column(index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(TextType)
    # Current approved version (semver)
    current_version: Mapped[str | None] = mapped_column(String(50))
    # Status
    status: Mapped[AgentStatus] = mapped_column(
        SQLEnum(AgentStatus, values_callable=enum_values), default=AgentStatus.DRAFT, nullable=False, index=True
    )
    # Role template reference (for reusable agent configurations)
    role_template_id: Mapped[str | None] = mapped_column(PG_UUID(as_uuid=False), nullable=True)

    __table_args__ = (
        UniqueConstraint("project_id", "name", name="uq_agent_project_name"),
        Index("ix_agents_project_status", "project_id", "status"),
    )

    def __repr__(self) -> str:
        return f"<Agent {self.id} {self.name} v{self.current_version} {self.status}>"


class AgentVersion(Base, TimestampMixin):
    """Agent version with full configuration."""

    __tablename__ = "agent_versions"

    id: Mapped[UUID7PK]
    agent_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("agents.id", ondelete="CASCADE"), index=True
    )
    version: Mapped[str] = mapped_column(String(50), nullable=False)  # semver
    # Configuration
    config: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    # Validation
    status: Mapped[AgentVersionStatus] = mapped_column(
        SQLEnum(AgentVersionStatus, values_callable=enum_values), default=AgentVersionStatus.DRAFT, nullable=False, index=True
    )
    validation_errors: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, nullable=False)
    # Approval
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approved_by: Mapped[str | None] = mapped_column(PG_UUID(as_uuid=False))
    # Retirement
    retired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    retired_by: Mapped[str | None] = mapped_column(PG_UUID(as_uuid=False))

    __table_args__ = (
        UniqueConstraint("agent_id", "version", name="uq_agent_version"),
        Index("ix_agent_versions_agent_status", "agent_id", "status"),
    )

    def __repr__(self) -> str:
        return f"<AgentVersion {self.agent_id} v{self.version} {self.status}>"


# ============================================================================
# P0: Agent Run Models
# ============================================================================

class AgentRunStatus(StrEnum):
    """Agent run execution status."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    WAITING_APPROVAL = "waiting_approval"


class AgentRun(Base, TimestampMixin):
    """Agent execution run record."""

    __tablename__ = "agent_runs"

    id: Mapped[UUID7PK]
    agent_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("agents.id", ondelete="CASCADE"), index=True
    )
    version_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("agent_versions.id", ondelete="CASCADE"), index=True
    )
    project_id: Mapped[ProjectFK] = mapped_column(index=True)
    # Execution
    status: Mapped[AgentRunStatus] = mapped_column(
        SQLEnum(AgentRunStatus, values_callable=enum_values), default=AgentRunStatus.PENDING, nullable=False, index=True
    )
    input_data: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    output_data: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    error: Mapped[str | None] = mapped_column(TextType, nullable=True)
    # Runtime
    runtime_adapter: Mapped[str | None] = mapped_column(String(50), nullable=True)  # hermes, local, etc.
    attempt_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # Budget
    budget_usd: Mapped[float | None] = mapped_column(nullable=True)
    tokens_used: Mapped[int | None] = mapped_column(nullable=True)
    cost_usd: Mapped[float | None] = mapped_column(nullable=True)
    # Timing
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Trigger
    triggered_by: Mapped[str | None] = mapped_column(PG_UUID(as_uuid=False), nullable=True)
    trigger_type: Mapped[str | None] = mapped_column(String(50), nullable=True)  # api, schedule, webhook, chat

    __table_args__ = (
        Index("ix_agent_runs_agent_status", "agent_id", "status"),
        Index("ix_agent_runs_project_status", "project_id", "status"),
        Index("ix_agent_runs_started_at", "started_at"),
    )

    def __repr__(self) -> str:
        return f"<AgentRun {self.id} agent={self.agent_id} status={self.status}>"


# ============================================================================
# P0: Asset & ScopeAsset Models
# ============================================================================

class AssetStatus(StrEnum):
    """Asset registration status."""

    REGISTERED = "registered"
    VERIFIED = "verified"
    ARCHIVED = "archived"
    QUARANTINED = "quarantined"


class InclusionType(StrEnum):
    """Scope asset inclusion type."""

    AUTHORIZED = "authorized"
    UNAUTHORIZED = "unauthorized"
    EXCLUDED = "excluded"


class Asset(Base, TimestampMixin):
    """Registered asset (domain, IP, repo, cloud resource, etc.)."""

    __tablename__ = "assets"

    id: Mapped[UUID7PK]
    project_id: Mapped[ProjectFK] = mapped_column(index=True)
    kind: Mapped[str] = mapped_column(String(50), nullable=False, index=True)  # domain, ip, repo, s3, k8s, etc.
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    locator: Mapped[str] = mapped_column(TextType, nullable=False)  # canonical identifier (FQDN, CIDR, git URL, ARN, etc.)
    asset_metadata: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    content_sha256: Mapped[bytes | None] = mapped_column(nullable=True)  # content hash for integrity
    storage_key: Mapped[str | None] = mapped_column(TextType, nullable=True)  # object storage key if stored
    status: Mapped[AssetStatus] = mapped_column(
        SQLEnum(AssetStatus, values_callable=enum_values), default=AssetStatus.REGISTERED, nullable=False, index=True
    )

    # Relationships
    project: Mapped[Project] = relationship()
    scope_associations: Mapped[list["ScopeAsset"]] = relationship(back_populates="asset", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_assets_project_kind", "project_id", "kind"),
    )

    def __repr__(self) -> str:
        return f"<Asset {self.id} project={self.project_id} kind={self.kind} locator={self.locator[:50]}>"


class ScopeAsset(Base):
    """Scope-Asset association with inclusion/exclusion semantics."""

    __tablename__ = "scope_assets"

    scope_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("project_scopes.id", ondelete="CASCADE"), primary_key=True
    )
    asset_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("assets.id", ondelete="CASCADE"), primary_key=True
    )
    inclusion: Mapped[InclusionType] = mapped_column(
        SQLEnum(InclusionType, values_callable=enum_values), default=InclusionType.AUTHORIZED, nullable=False
    )

    # Relationships
    scope: Mapped[ProjectScope] = relationship()
    asset: Mapped[Asset] = relationship(back_populates="scope_associations")

    def __repr__(self) -> str:
        return f"<ScopeAsset scope={self.scope_id} asset={self.asset_id} inclusion={self.inclusion}>"


# ============================================================================
# P2: Provider Registry, Model Registry, Credential Envelope Encryption
# ============================================================================

class ProviderKind(StrEnum):
    """Supported provider kinds."""

    OPENAI_COMPATIBLE = "openai_compatible"
    ANTHROPIC = "anthropic"
    GEMINI = "gemini"
    AZURE_OPENAI = "azure_openai"
    BEDROCK = "bedrock"
    VERTEX_AI = "vertex_ai"
    HUGGINGFACE = "huggingface"
    OLLAMA = "ollama"
    LOCAL = "local"
    CUSTOM = "custom"


class ProviderStatus(StrEnum):
    """Provider connection status."""

    UNKNOWN = "unknown"
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    DISABLED = "disabled"


class ModelProvider(Base, TimestampMixin):
    """Provider registry - configured LLM providers available to projects."""

    __tablename__ = "model_providers"

    id: Mapped[UUID7PK]
    project_id: Mapped[ProjectFK] = mapped_column(index=True)
    # Provider identifier (e.g., "openai", "anthropic", "azure-eastus")
    provider_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    # Human-readable name
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    # Provider kind
    kind: Mapped[ProviderKind] = mapped_column(
        SQLEnum(ProviderKind, values_callable=enum_values), nullable=False, index=True
    )
    # Base URL for API (for OpenAI-compatible, Azure, etc.)
    base_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    # Default headers
    default_headers: Mapped[dict[str, str]] = mapped_column(JSONB, default=dict, nullable=False)
    # Health check configuration
    health_check_path: Mapped[str | None] = mapped_column(String(200), nullable=True)
    health_check_interval_sec: Mapped[int] = mapped_column(default=60)
    # Rate limits (provider-level)
    rate_limit_requests_per_min: Mapped[int | None] = mapped_column(nullable=True)
    rate_limit_tokens_per_min: Mapped[int | None] = mapped_column(nullable=True)
    # Fallback policy
    fallback_provider_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # Circuit breaker settings
    circuit_breaker_threshold: Mapped[int] = mapped_column(default=5)
    circuit_breaker_timeout_sec: Mapped[int] = mapped_column(default=60)
    # Status
    status: Mapped[ProviderStatus] = mapped_column(
        SQLEnum(ProviderStatus, values_callable=enum_values), default=ProviderStatus.UNKNOWN, nullable=False
    )
    # Last health check
    last_health_check_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_health_check_result: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    # Metadata
    provider_metadata: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    # Enabled flag
    enabled: Mapped[bool] = mapped_column(default=True, nullable=False)

    # Relationships
    project: Mapped[Project] = relationship()
    models: Mapped[list["Model"]] = relationship(back_populates="provider", cascade="all, delete-orphan")
    credentials: Mapped[list["ProviderCredential"]] = relationship(
        back_populates="provider",
        primaryjoin="and_(ModelProvider.project_id==ProviderCredential.project_id, ModelProvider.provider_id==ProviderCredential.provider_id)",
        foreign_keys="[ProviderCredential.project_id, ProviderCredential.provider_id]",
        viewonly=True,
    )

    __table_args__ = (
        UniqueConstraint("project_id", "provider_id", name="uq_model_provider"),
        Index("ix_model_providers_project_kind", "project_id", "kind"),
        Index("ix_model_providers_status", "project_id", "status"),
    )

    def __repr__(self) -> str:
        return f"<ModelProvider {self.id} {self.provider_id} ({self.kind}) {self.status}>"


class ModelCapability(StrEnum):
    """Model capabilities."""

    CHAT = "chat"
    COMPLETION = "completion"
    EMBEDDING = "embedding"
    IMAGE_GENERATION = "image_generation"
    IMAGE_ANALYSIS = "image_analysis"
    AUDIO_TRANSCRIPTION = "audio_transcription"
    AUDIO_GENERATION = "audio_generation"
    MODERATION = "moderation"
    FUNCTION_CALLING = "function_calling"
    STRUCTURED_OUTPUT = "structured_output"
    VISION = "vision"
    REASONING = "reasoning"


class ModelStatus(StrEnum):
    """Model lifecycle status."""

    ACTIVE = "active"
    DEPRECATED = "deprecated"
    RETIRED = "retired"
    TESTING = "testing"


class Model(Base, TimestampMixin):
    """Model registry - specific models available from providers."""

    __tablename__ = "models"

    id: Mapped[UUID7PK]
    project_id: Mapped[ProjectFK] = mapped_column(index=True)
    provider_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("model_providers.id", ondelete="CASCADE"), index=True
    )
    # Model identifier (e.g., "gpt-4o", "claude-3-5-sonnet", "gemini-1.5-pro")
    model_id: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    # Human-readable name
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    # Capabilities
    capabilities: Mapped[list[ModelCapability]] = mapped_column(
        JSONB, default=list, nullable=False
    )
    # Context window
    context_window: Mapped[int] = mapped_column(default=4096)
    max_output_tokens: Mapped[int | None] = mapped_column(nullable=True)
    # Pricing (per 1M tokens in USD)
    input_price_per_1m_usd: Mapped[Decimal] = mapped_column(DECIMAL(18, 8), default=0)
    output_price_per_1m_usd: Mapped[Decimal] = mapped_column(DECIMAL(18, 8), default=0)
    # Embedding dimensions (if embedding model)
    embedding_dimensions: Mapped[int | None] = mapped_column(nullable=True)
    # Model parameters (temperature defaults, etc.)
    default_parameters: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    # Supported parameters schema
    supported_parameters: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    # Status
    status: Mapped[ModelStatus] = mapped_column(
        SQLEnum(ModelStatus, values_callable=enum_values), default=ModelStatus.ACTIVE, nullable=False
    )
    # Deprecation info
    deprecated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deprecated_reason: Mapped[str | None] = mapped_column(TextType)
    # Metadata
    model_metadata: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)

    # Relationships
    project: Mapped[Project] = relationship()
    provider: Mapped[ModelProvider] = relationship(back_populates="models")

    __table_args__ = (
        UniqueConstraint("provider_id", "model_id", name="uq_model_provider_model"),
        Index("ix_models_project_capabilities", "project_id"),
        Index("ix_models_status", "project_id", "status"),
    )

    def __repr__(self) -> str:
        return f"<Model {self.id} {self.model_id} ({self.provider_id}) {self.status}>"


# Update ProviderCredential with full envelope encryption support
# Note: The existing ProviderCredential class at line 462 will be extended
# We add the encryption fields here as a new class that extends the concept

class CredentialEncryptionAlgorithm(StrEnum):
    """Encryption algorithms for credential envelope."""

    AES256_GCM = "aes256_gcm"
    CHACHA20_POLY1305 = "chacha20_poly1305"


class ProviderCredentialEnvelope(Base, TimestampMixin):
    """Full envelope encryption record for provider credentials.
    
    This complements the simpler ProviderCredential model with proper
    envelope encryption (DEK + KEK wrapping, key rotation, audit).
    """

    __tablename__ = "provider_credential_envelopes"

    id: Mapped[UUID7PK]
    project_id: Mapped[ProjectFK] = mapped_column(index=True)
    provider_id: Mapped[str] = mapped_column(String(100), index=True)
    # Label for multiple credentials per provider
    label: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # Encrypted Data Encryption Key (DEK) wrapped by KEK
    wrapped_dek: Mapped[bytes] = mapped_column(nullable=False)
    # Key ID of the KEK used to wrap the DEK
    kek_key_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    # Algorithm used
    algorithm: Mapped[CredentialEncryptionAlgorithm] = mapped_column(
        SQLEnum(CredentialEncryptionAlgorithm, values_callable=enum_values),
        default=CredentialEncryptionAlgorithm.AES256_GCM,
        nullable=False,
    )
    # Encrypted credential payload (encrypted with DEK)
    encrypted_payload: Mapped[bytes] = mapped_column(nullable=False)
    # Associated authenticated data (AAD) for integrity
    aad: Mapped[bytes | None] = mapped_column(nullable=True)
    # Nonce/IV used for encryption
    nonce: Mapped[bytes] = mapped_column(nullable=False)
    # Key rotation
    rotated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    rotated_by: Mapped[str | None] = mapped_column(PG_UUID(as_uuid=False))
    previous_kek_key_id: Mapped[str | None] = mapped_column(String(100))
    # Access tracking
    last_accessed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    access_count: Mapped[int] = mapped_column(default=0)
    # Status
    active: Mapped[bool] = mapped_column(default=True, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_by: Mapped[str | None] = mapped_column(PG_UUID(as_uuid=False))
    revoked_reason: Mapped[str | None] = mapped_column(TextType)

    __table_args__ = (
        UniqueConstraint("project_id", "provider_id", "label", name="uq_provider_credential_envelope"),
        Index("ix_provider_credential_envelopes_project_provider", "project_id", "provider_id"),
        Index("ix_provider_credential_envelopes_kek", "kek_key_id"),
    )

    def __repr__(self) -> str:
        return f"<ProviderCredentialEnvelope {self.id} project={self.project_id} provider={self.provider_id} active={self.active}>"


class UsageRecord(Base, TimestampMixin):
    """Per-call usage record for Gateway accounting and reconciliation.
    
    Links each LLM call to the provider, model, project, and attempt for
    accurate cost tracking and budget enforcement.
    """

    __tablename__ = "usage_records"

    id: Mapped[UUID7PK]
    project_id: Mapped[ProjectFK] = mapped_column(index=True)
    # Optional: link to task run / attempt for execution context
    task_run_id: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("task_runs.id", ondelete="SET NULL"), nullable=True, index=True
    )
    attempt_id: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("attempts.id", ondelete="SET NULL"), nullable=True, index=True
    )
    # Provider & Model
    provider_id: Mapped[str] = mapped_column(String(100), index=True)
    model_id: Mapped[str] = mapped_column(String(200), index=True)
    # Request details
    request_type: Mapped[str] = mapped_column(String(50), index=True)  # chat, embedding, etc.
    # Token usage
    prompt_tokens: Mapped[int] = mapped_column(default=0)
    completion_tokens: Mapped[int] = mapped_column(default=0)
    total_tokens: Mapped[int] = mapped_column(default=0, index=True)
    # Cost (USD)
    prompt_cost_usd: Mapped[Decimal] = mapped_column(DECIMAL(18, 8), default=0)
    completion_cost_usd: Mapped[Decimal] = mapped_column(DECIMAL(18, 8), default=0)
    total_cost_usd: Mapped[Decimal] = mapped_column(DECIMAL(18, 8), default=0, index=True)
    # Pricing snapshot (for audit)
    input_price_per_1m_usd: Mapped[Decimal] = mapped_column(DECIMAL(18, 8), default=0)
    output_price_per_1m_usd: Mapped[Decimal] = mapped_column(DECIMAL(18, 8), default=0)
    # Latency
    latency_ms: Mapped[int] = mapped_column(default=0)
    # Status
    status: Mapped[str] = mapped_column(String(50), default="success", index=True)  # success, error, timeout, refused
    error_message: Mapped[str | None] = mapped_column(TextType)
    # Refusal details (if refused by Gateway)
    refusal_reason: Mapped[str | None] = mapped_column(String(100))
    refusal_details: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    # Request/response metadata
    request_metadata: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    response_metadata: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    # Idempotency key for exactly-once recording
    idempotency_key: Mapped[str | None] = mapped_column(String(100), index=True)
    # Timestamp
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)

    __table_args__ = (
        Index("ix_usage_records_project_occurred", "project_id", "occurred_at"),
        Index("ix_usage_records_task_run", "task_run_id"),
        Index("ix_usage_records_attempt", "attempt_id"),
        Index("ix_usage_records_provider_model", "provider_id", "model_id"),
        Index("ix_usage_records_idempotency", "idempotency_key"),
    )

    def __repr__(self) -> str:
        return f"<UsageRecord {self.id} {self.model_id} tokens={self.total_tokens} cost=${self.total_cost_usd}>"


# ============================================================================
# P2/P6: Knowledge / Dictionary / Embedding Models (Part 2 of doc 07)
# ============================================================================

class KnowledgeSourceKind(StrEnum):
    """Source type for knowledge entries."""

    CVE = "cve"
    CWE = "cwe"
    CAPEC = "capec"
    ATTACK = "attack"
    OWASP = "owasp"
    NIST = "nist"
    CISA = "cisa"
    ISO27001 = "iso27001"
    RFC = "rfc"
    VENDOR_ADVISORY = "vendor_advisory"
    OFFICIAL_DOC = "official_doc"
    BOOK_PAPER = "book_paper"
    INTERNAL = "internal"
    OTHER = "other"


class KnowledgeSourceReliability(StrEnum):
    """Source reliability rating."""

    AUTHORITATIVE = "authoritative"
    REPUTABLE = "reputable"
    COMMUNITY = "community"
    UNVERIFIED = "unverified"


class KnowledgeSourceStatus(StrEnum):
    """Source lifecycle status."""

    ACTIVE = "active"
    SUPERSEDED = "superseded"
    RETIRED = "retired"


class KnowledgeSource(Base, TimestampMixin):
    """Knowledge source — authoritative reference (CVE, CWE, standard, etc.)."""

    __tablename__ = "knowledge_sources"

    id: Mapped[UUID7PK]
    org_id: Mapped[OrgFK] = mapped_column(index=True)
    kind: Mapped[KnowledgeSourceKind] = mapped_column(
        SQLEnum(KnowledgeSourceKind, values_callable=enum_values, name="knowledge_source_kind"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    publisher: Mapped[str | None] = mapped_column(String(300))
    url: Mapped[str | None] = mapped_column(String(1000))
    identifier: Mapped[str | None] = mapped_column(String(100), index=True)  # e.g., CWE-89
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    content_sha256: Mapped[bytes | None] = mapped_column(nullable=True)  # snapshot hash
    snapshot_ref: Mapped[str | None] = mapped_column(String(500), nullable=True)  # object storage key if license allows
    license: Mapped[str | None] = mapped_column(String(100))  # SPDX id or free text
    redistribution_allowed: Mapped[bool] = mapped_column(default=False, nullable=False)
    reliability: Mapped[KnowledgeSourceReliability] = mapped_column(
        SQLEnum(KnowledgeSourceReliability, values_callable=enum_values, name="knowledge_source_reliability"),
        default=KnowledgeSourceReliability.UNVERIFIED,
        nullable=False,
    )
    status: Mapped[KnowledgeSourceStatus] = mapped_column(
        SQLEnum(KnowledgeSourceStatus, values_callable=enum_values, name="knowledge_source_status"),
        default=KnowledgeSourceStatus.ACTIVE,
        nullable=False,
        index=True,
    )

    __table_args__ = (
        UniqueConstraint("org_id", "kind", "identifier", name="uq_knowledge_source_org_kind_identifier"),
        Index("ix_knowledge_sources_org_kind", "org_id", "kind"),
        Index("ix_knowledge_sources_verified", "org_id", "last_verified_at"),
    )

    def __repr__(self) -> str:
        return f"<KnowledgeSource {self.id} org={self.org_id} kind={self.kind} id={self.identifier}>"

    # Relationships
    terms: Mapped[list["ConceptTerm"]] = relationship(
        "ConceptTerm",
        back_populates="source",
    )
    concept_references: Mapped[list["ConceptReference"]] = relationship(
        "ConceptReference",
        back_populates="source",
    )


class KnowledgeScope(StrEnum):
    """Visibility scope for concepts."""

    GLOBAL_CURATED = "global_curated"
    ORG_PRIVATE = "org_private"


class ConceptKind(StrEnum):
    """Type of concept."""

    TERM = "term"
    WEAKNESS = "weakness"
    VULNERABILITY = "vulnerability"
    ATTACK_PATTERN = "attack_pattern"
    TECHNIQUE = "technique"
    CONTROL = "control"
    STANDARD = "standard"
    TOOL = "tool"
    PROTOCOL = "protocol"
    FRAMEWORK = "framework"
    PRACTICE = "practice"


class ConceptStatus(StrEnum):
    """Concept lifecycle status."""

    CANDIDATE = "candidate"
    IN_REVIEW = "in_review"
    PUBLISHED = "published"
    DEPRECATED = "deprecated"
    REJECTED = "rejected"


class ConceptOrigin(StrEnum):
    """How the concept originated."""

    HUMAN = "human"
    IMPORT = "import"
    AI_DRAFT = "ai_draft"


class KnowledgeConcept(Base, TimestampMixin):
    """Language-independent concept (e.g., "SQL injection")."""

    __tablename__ = "knowledge_concepts"

    id: Mapped[UUID7PK]
    org_id: Mapped[OrgFK] = mapped_column(index=True)
    scope: Mapped[KnowledgeScope] = mapped_column(
        SQLEnum(KnowledgeScope, values_callable=enum_values, name="knowledge_scope"),
        default=KnowledgeScope.ORG_PRIVATE,
        nullable=False,
        index=True,
    )
    slug: Mapped[str] = mapped_column(String(200), nullable=False)  # stable ASCII key
    category: Mapped[str | None] = mapped_column(String(100))  # appsec, network, cloud, etc.
    concept_kind: Mapped[ConceptKind] = mapped_column(
        SQLEnum(ConceptKind, values_callable=enum_values, name="concept_kind"),
        default=ConceptKind.TERM,
        nullable=False,
        index=True,
    )
    external_ids: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)  # {"cwe": "CWE-89"}
    current_version_id: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("concept_versions.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[ConceptStatus] = mapped_column(
        SQLEnum(ConceptStatus, values_callable=enum_values, name="concept_status"),
        default=ConceptStatus.CANDIDATE,
        nullable=False,
        index=True,
    )
    origin: Mapped[ConceptOrigin] = mapped_column(
        SQLEnum(ConceptOrigin, values_callable=enum_values, name="concept_origin"),
        default=ConceptOrigin.HUMAN,
        nullable=False,
    )
    canonical_key: Mapped[str] = mapped_column(String(300), nullable=False)  # normalized English term

    __table_args__ = (
        UniqueConstraint("org_id", "slug", name="uq_knowledge_concept_org_slug"),
        Index(
            "uq_knowledge_concept_canonical_published",
            "org_id", "canonical_key",
            unique=True,
            postgresql_where=sa_text("status IN ('published','in_review')")
        ),
        Index("ix_knowledge_concepts_org_scope_status", "org_id", "scope", "status"),
        Index("ix_knowledge_concepts_category", "org_id", "category"),
    )

    def __repr__(self) -> str:
        return f"<KnowledgeConcept {self.id} org={self.org_id} slug={self.slug} status={self.status}>"

    # Relationships
    terms: Mapped[list["ConceptTerm"]] = relationship(
        "ConceptTerm",
        back_populates="concept",
        cascade="all, delete-orphan",
    )
    current_version: Mapped["ConceptVersion | None"] = relationship(
        "ConceptVersion",
        foreign_keys=[current_version_id],
        post_update=True,
    )
    versions: Mapped[list["ConceptVersion"]] = relationship(
        "ConceptVersion",
        back_populates="concept",
        foreign_keys="ConceptVersion.concept_id",
        order_by="ConceptVersion.version_no",
    )


class TermKind(StrEnum):
    """Term variant kind."""

    PREFERRED = "preferred"
    ALTERNATIVE = "alternative"
    ABBREVIATION = "abbreviation"
    TRANSLITERATION = "transliteration"
    DEPRECATED = "deprecated"


class TermLang(StrEnum):
    """Supported languages."""

    EN = "en"
    FA = "fa"


class ConceptTerm(Base, TimestampMixin):
    """Term in a specific language for a concept."""

    __tablename__ = "concept_terms"

    id: Mapped[UUID7PK]
    concept_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("knowledge_concepts.id", ondelete="CASCADE"), index=True
    )
    lang: Mapped[TermLang] = mapped_column(
        SQLEnum(TermLang, values_callable=enum_values, name="term_lang"), nullable=False
    )
    text: Mapped[str] = mapped_column(String(500), nullable=False)
    text_normalized: Mapped[str] = mapped_column(String(500), nullable=False, index=True)  # for search
    kind: Mapped[TermKind] = mapped_column(
        SQLEnum(TermKind, values_callable=enum_values, name="term_kind"),
        default=TermKind.ALTERNATIVE,
        nullable=False,
    )
    usage_note: Mapped[str | None] = mapped_column(TextType)
    source_id: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("knowledge_sources.id", ondelete="SET NULL"), nullable=True
    )

    __table_args__ = (
        UniqueConstraint("concept_id", "lang", "text_normalized", name="uq_concept_term"),
        # Partial unique index for preferred term per lang - PostgreSQL only
        # SQLite doesn't support partial indexes, so we handle this in application logic
        Index("ix_concept_terms_lang_normalized", "lang", "text_normalized"),
        # GIN trigram index for fuzzy search - created in migration
    )

    def __repr__(self) -> str:
        return f"<ConceptTerm {self.id} concept={self.concept_id} {self.lang}={self.text}>"

    # Relationships
    concept: Mapped["KnowledgeConcept"] = relationship(
        "KnowledgeConcept",
        back_populates="terms",
    )
    source: Mapped["KnowledgeSource | None"] = relationship(
        "KnowledgeSource",
        back_populates="terms",
    )


class ConceptVersionStatus(StrEnum):
    """Version approval status."""

    DRAFT = "draft"
    SUBMITTED = "submitted"
    APPROVED = "approved"
    REJECTED = "rejected"
    SUPERSEDED = "superseded"


class ConceptVersionCreatedByKind(StrEnum):
    USER = "user"
    IMPORT = "import"
    AGENT = "agent"


class ConceptVersion(Base, TimestampMixin):
    """Immutable content version for a concept."""

    __tablename__ = "concept_versions"

    id: Mapped[UUID7PK]
    concept_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("knowledge_concepts.id", ondelete="CASCADE"), index=True
    )
    version_no: Mapped[int] = mapped_column(nullable=False)
    original_definition: Mapped[str | None] = mapped_column(TextType)  # verbatim from source
    original_definition_source_id: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("knowledge_sources.id", ondelete="SET NULL"), nullable=True
    )
    explanation_en: Mapped[str | None] = mapped_column(TextType)
    explanation_fa: Mapped[str | None] = mapped_column(TextType)
    technical_explanation: Mapped[str | None] = mapped_column(TextType)
    practical_context: Mapped[str | None] = mapped_column(TextType)
    examples: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    change_summary: Mapped[str | None] = mapped_column(TextType)
    created_by_kind: Mapped[ConceptVersionCreatedByKind] = mapped_column(
        SQLEnum(ConceptVersionCreatedByKind, values_callable=enum_values, name="concept_version_created_by_kind"), nullable=False
    )
    created_by_id: Mapped[str | None] = mapped_column(PG_UUID(as_uuid=False), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    status: Mapped[ConceptVersionStatus] = mapped_column(
        SQLEnum(ConceptVersionStatus, values_callable=enum_values, name="concept_version_status"),
        default=ConceptVersionStatus.DRAFT,
        nullable=False,
        index=True,
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    content_hash: Mapped[bytes | None] = mapped_column(nullable=True)

    __table_args__ = (
        UniqueConstraint("concept_id", "version_no", name="uq_concept_version"),
        Index("ix_concept_versions_concept_status", "concept_id", "status"),
    )

    def __repr__(self) -> str:
        return f"<ConceptVersion {self.id} concept={self.concept_id} v{self.version_no} {self.status}>"

    # Relationships
    concept: Mapped["KnowledgeConcept"] = relationship(
        "KnowledgeConcept",
        back_populates="versions",
        foreign_keys=[concept_id],
    )
    original_source: Mapped["KnowledgeSource | None"] = relationship(
        "KnowledgeSource",
        foreign_keys=[original_definition_source_id],
    )
    created_by: Mapped["User | None"] = relationship(
        "User",
        foreign_keys=[created_by_id],
    )
    references: Mapped[list["ConceptReference"]] = relationship(
        "ConceptReference",
        back_populates="concept_version",
        cascade="all, delete-orphan",
    )


class RelationshipType(StrEnum):
    PARENT_OF = "parent_of"
    INSTANCE_OF = "instance_of"
    RELATED_TO = "related_to"
    MITIGATED_BY = "mitigated_by"
    EXPLOITS_WEAKNESS = "exploits_weakness"
    AFFECTS = "affects"
    MAPPED_TO = "mapped_to"
    DETECTED_BY = "detected_by"
    REQUIRES = "requires"
    SUPERSEDES = "supersedes"
    TRANSLATION_VARIANT_OF = "translation_variant_of"


class RelationshipConfidence(StrEnum):
    AUTHORITATIVE = "authoritative"
    CURATED = "curated"
    SUGGESTED = "suggested"


class RelationshipStatus(StrEnum):
    SUGGESTED = "suggested"
    APPROVED = "approved"
    REJECTED = "rejected"


class ConceptRelationship(Base, TimestampMixin):
    """Relationship between concepts (knowledge graph edges)."""

    __tablename__ = "concept_relationships"

    id: Mapped[UUID7PK]
    from_concept_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("knowledge_concepts.id", ondelete="CASCADE"), index=True
    )
    to_concept_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("knowledge_concepts.id", ondelete="CASCADE"), index=True
    )
    rel_type: Mapped[RelationshipType] = mapped_column(
        SQLEnum(RelationshipType, values_callable=enum_values, name="relationship_type"), nullable=False
    )
    directed: Mapped[bool] = mapped_column(default=True, nullable=False)
    source_id: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("knowledge_sources.id", ondelete="SET NULL"), nullable=True
    )
    confidence: Mapped[RelationshipConfidence] = mapped_column(
        SQLEnum(RelationshipConfidence, values_callable=enum_values, name="relationship_confidence"),
        default=RelationshipConfidence.SUGGESTED,
        nullable=False,
    )
    status: Mapped[RelationshipStatus] = mapped_column(
        SQLEnum(RelationshipStatus, values_callable=enum_values, name="relationship_status"),
        default=RelationshipStatus.SUGGESTED,
        nullable=False,
        index=True,
    )
    created_by_kind: Mapped[ConceptVersionCreatedByKind] = mapped_column(
        SQLEnum(ConceptVersionCreatedByKind, values_callable=enum_values, name="concept_version_created_by_kind"), nullable=False
    )
    reviewed_by: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    __table_args__ = (
        UniqueConstraint("from_concept_id", "to_concept_id", "rel_type", name="uq_concept_relationship"),
        CheckConstraint("from_concept_id <> to_concept_id", name="ck_concept_relationship_no_self"),
        Index("ix_concept_relationships_to_status", "to_concept_id", "status"),
        Index("ix_concept_relationships_type_status", "rel_type", "status"),
    )

    def __repr__(self) -> str:
        return f"<ConceptRelationship {self.from_concept_id} -{self.rel_type}-> {self.to_concept_id} {self.status}>"


class ReferenceSupport(StrEnum):
    DEFINITION = "definition"
    EXPLANATION = "explanation"
    EXAMPLE = "example"
    STANDARD_MAPPING = "standard_mapping"
    OTHER = "other"


class ConceptReference(Base, TimestampMixin):
    """Reference from a concept version to a source."""

    __tablename__ = "concept_references"

    id: Mapped[UUID7PK]
    concept_version_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("concept_versions.id", ondelete="CASCADE"), index=True
    )
    source_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("knowledge_sources.id", ondelete="CASCADE"), index=True
    )
    locator: Mapped[str | None] = mapped_column(String(500))  # section/anchor
    support: Mapped[ReferenceSupport] = mapped_column(
        SQLEnum(ReferenceSupport, values_callable=enum_values, name="reference_support"), nullable=False
    )
    quote_hash: Mapped[bytes | None] = mapped_column(nullable=True)

    __table_args__ = (
        UniqueConstraint("concept_version_id", "source_id", "locator", name="uq_concept_reference"),
    )

    def __repr__(self) -> str:
        return f"<ConceptReference version={self.concept_version_id} source={self.source_id} support={self.support}>"

    # Relationships
    source: Mapped["KnowledgeSource"] = relationship(
        "KnowledgeSource",
        back_populates="concept_references",
    )
    concept_version: Mapped["ConceptVersion"] = relationship(
        "ConceptVersion",
        foreign_keys=[concept_version_id],
        back_populates="references",
    )


class ConceptTag(Base):
    """Tag on a concept (controlled + free tags)."""

    __tablename__ = "concept_tags"

    concept_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("knowledge_concepts.id", ondelete="CASCADE"), primary_key=True
    )
    tag: Mapped[str] = mapped_column(String(100), primary_key=True)

    def __repr__(self) -> str:
        return f"<ConceptTag concept={self.concept_id} tag={self.tag}>"


class ReviewTaskKind(StrEnum):
    NEW_CONCEPT = "new_concept"
    EDIT = "edit"
    TRANSLATION = "translation"
    RELATIONSHIP = "relationship"
    DUPLICATE_MERGE = "duplicate_merge"
    CONFLICT = "conflict"
    OUTDATED_CHECK = "outdated_check"


class ReviewTaskState(StrEnum):
    OPEN = "open"
    CLAIMED = "claimed"
    CHANGES_REQUESTED = "changes_requested"
    APPROVED = "approved"
    REJECTED = "rejected"
    ESCALATED = "escalated"


class ReviewTask(Base, TimestampMixin):
    """Review queue task for concept/relationship changes."""

    __tablename__ = "review_tasks"

    id: Mapped[UUID7PK]
    concept_version_id: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("concept_versions.id", ondelete="SET NULL"), nullable=True
    )
    relationship_id: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("concept_relationships.id", ondelete="SET NULL"), nullable=True
    )
    kind: Mapped[ReviewTaskKind] = mapped_column(
        SQLEnum(ReviewTaskKind, values_callable=enum_values, name="review_task_kind"), nullable=False
    )
    state: Mapped[ReviewTaskState] = mapped_column(
        SQLEnum(ReviewTaskState, values_callable=enum_values, name="review_task_state"),
        default=ReviewTaskState.OPEN,
        nullable=False,
        index=True,
    )
    assigned_to: Mapped[str | None] = mapped_column(PG_UUID(as_uuid=False), ForeignKey("users.id", ondelete="SET NULL"))
    required_roles: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)  # ["technical_reviewer"]
    opened_by_kind: Mapped[ConceptVersionCreatedByKind] = mapped_column(
        SQLEnum(ConceptVersionCreatedByKind, values_callable=enum_values, name="concept_version_created_by_kind"), nullable=False
    )
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decision_note: Mapped[str | None] = mapped_column(TextType)
    decided_by: Mapped[str | None] = mapped_column(PG_UUID(as_uuid=False), ForeignKey("users.id", ondelete="SET NULL"))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        Index("ix_review_tasks_state_kind", "state", "kind"),
        Index("ix_review_tasks_assigned", "assigned_to", "state"),
        Index("ix_review_tasks_due", "due_at"),
    )

    def __repr__(self) -> str:
        return f"<ReviewTask {self.id} kind={self.kind} state={self.state}>"


class KnowledgeFlagKind(StrEnum):
    POSSIBLE_DUPLICATE = "possible_duplicate"
    CONFLICTING_DEFINITION = "conflicting_definition"
    OUTDATED = "outdated"
    BROKEN_REFERENCE = "broken_reference"
    LICENSE_ISSUE = "license_issue"


class KnowledgeFlagState(StrEnum):
    OPEN = "open"
    RESOLVED = "resolved"
    DISMISSED = "dismissed"


class KnowledgeFlag(Base, TimestampMixin):
    """Automated or manual flag on a concept for review."""

    __tablename__ = "knowledge_flags"

    id: Mapped[UUID7PK]
    concept_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("knowledge_concepts.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[KnowledgeFlagKind] = mapped_column(
        SQLEnum(KnowledgeFlagKind, values_callable=enum_values, name="knowledge_flag_kind"), nullable=False, index=True
    )
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    state: Mapped[KnowledgeFlagState] = mapped_column(
        SQLEnum(KnowledgeFlagState, values_callable=enum_values, name="knowledge_flag_state"),
        default=KnowledgeFlagState.OPEN,
        nullable=False,
        index=True,
    )
    detected_by: Mapped[str] = mapped_column(String(100), nullable=False)  # "system:dedupe" or user id
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        Index("ix_knowledge_flags_concept_state", "concept_id", "state"),
        Index("ix_knowledge_flags_kind_state", "kind", "state"),
    )

    def __repr__(self) -> str:
        return f"<KnowledgeFlag {self.id} concept={self.concept_id} kind={self.kind} state={self.state}>"


class EmbeddingOwnerKind(StrEnum):
    CONCEPT_VERSION = "concept_version"
    FINDING = "finding"
    MEMORY_RECORD = "memory_record"
    DOCUMENT_CHUNK = "document_chunk"
    EVIDENCE = "evidence"


class EmbeddingStatus(StrEnum):
    CURRENT = "current"
    STALE = "stale"
    DELETED = "deleted"


class Embedding(Base, TimestampMixin):
    """Vector embedding for semantic search (pgvector)."""

    __tablename__ = "embeddings"

    id: Mapped[UUID7PK]
    org_id: Mapped[OrgFK] = mapped_column(index=True)
    project_id: Mapped[ProjectFK | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("projects.id", ondelete="CASCADE"), nullable=True, index=True
    )  # NULL = org-level corpus
    owner_kind: Mapped[EmbeddingOwnerKind] = mapped_column(
        SQLEnum(EmbeddingOwnerKind, values_callable=enum_values, name="embedding_owner_kind"), nullable=False, index=True
    )
    owner_id: Mapped[str] = mapped_column(PG_UUID(as_uuid=False), nullable=False, index=True)
    chunk_no: Mapped[int] = mapped_column(default=0, nullable=False)
    content_hash: Mapped[bytes] = mapped_column(nullable=False)  # hash of embedded text
    embedding_model: Mapped[str] = mapped_column(String(200), nullable=False)  # model identifier
    dimension: Mapped[int] = mapped_column(nullable=False)  # vector dimension
    vector: Mapped[list[float]] = mapped_column(PG_VECTOR(384), nullable=False)  # pgvector vector(N)
    lang: Mapped[str | None] = mapped_column(String(10))
    status: Mapped[EmbeddingStatus] = mapped_column(
        SQLEnum(EmbeddingStatus, values_callable=enum_values, name="embedding_status"),
        default=EmbeddingStatus.CURRENT,
        nullable=False,
        index=True,
    )

    __table_args__ = (
        UniqueConstraint("owner_kind", "owner_id", "chunk_no", "embedding_model", name="uq_embedding"),
        Index("ix_embeddings_org_project_kind", "org_id", "project_id", "owner_kind"),
        # ANN index on vector created in migration
    )


# ============================================================================
# Assessment / Findings / Reports Models (P7)
# ============================================================================

class AssessmentKind(StrEnum):
    """Type of assessment."""

    CODE_REVIEW = "code_review"
    CONFIG_REVIEW = "config_review"
    THREAT_MODELING = "threat_modeling"
    ARCHITECTURE_REVIEW = "architecture_review"
    DEPENDENCY_SCAN = "dependency_scan"
    CUSTOM = "custom"


class AssessmentStatus(StrEnum):
    """Assessment lifecycle status."""

    DRAFT = "draft"
    SCOPE_APPROVAL = "scope_approval"
    PLANNING = "planning"
    PLAN_APPROVAL = "plan_approval"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    REPORT_REVIEW = "report_review"
    RELEASED = "released"
    ARCHIVED = "archived"


class FindingStatus(StrEnum):
    """Finding lifecycle status."""

    AI_PROPOSED = "ai_proposed"
    VERIFICATION_PENDING = "verification_pending"
    VERIFIED = "verified"
    FALSE_POSITIVE = "false_positive"
    DUPLICATE = "duplicate"
    TRIAGED = "triaged"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    REMEDIATION_PLANNED = "remediation_planned"
    REMEDIATED = "remediated"
    REGRESSED = "regressed"


class FindingSeverity(StrEnum):
    """Finding severity levels (CVSS-aligned)."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFORMATIONAL = "informational"


class EvidenceType(StrEnum):
    """Type of evidence attached to a finding."""

    CODE_SNIPPET = "code_snippet"
    LOG_ENTRY = "log_entry"
    SCREENSHOT = "screenshot"
    DOCUMENT = "document"
    LINK = "link"
    TOOL_OUTPUT = "tool_output"


class ReportStatus(StrEnum):
    """Report lifecycle status."""

    DRAFT = "draft"
    REVIEW = "review"
    APPROVED = "approved"
    RELEASED = "released"
    ARCHIVED = "archived"


class ReportFormat(StrEnum):
    """Report output format."""

    MARKDOWN = "markdown"
    PDF = "pdf"
    HTML = "html"
    DOCX = "docx"
    JSON = "json"


class AssessmentTemplate(Base, TimestampMixin):
    """Assessment template defining the workflow structure."""

    __tablename__ = "assessment_templates"

    id: Mapped[UUID7PK]
    org_id: Mapped[OrgFK] = mapped_column(index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(TextType)
    kind: Mapped[AssessmentKind] = mapped_column(
        SQLEnum(AssessmentKind, values_callable=enum_values, name="assessment_kind"),
        nullable=False,
        index=True,
    )
    # Template definition: nodes, edges, parameters, required skills
    template_spec: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    # Required roles for approval
    required_approvers: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    # Default budget and limits
    default_budget_usd: Mapped[float | None] = mapped_column(nullable=True)
    default_timeout_ms: Mapped[int] = mapped_column(default=3600000)  # 1 hour
    # Version
    version: Mapped[int] = mapped_column(default=1, nullable=False)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)
    created_by: Mapped[str] = mapped_column(PG_UUID(as_uuid=False), ForeignKey("users.id", ondelete="SET NULL"))

    __table_args__ = (
        UniqueConstraint("org_id", "name", name="uq_assessment_template_name"),
        Index("ix_assessment_templates_org_kind", "org_id", "kind"),
    )

    def __repr__(self) -> str:
        return f"<AssessmentTemplate {self.id} {self.name} v{self.version}>"


class Assessment(Base, TimestampMixin):
    """An assessment instance - a security review of a target."""

    __tablename__ = "assessments"

    id: Mapped[UUID7PK]
    org_id: Mapped[OrgFK] = mapped_column(index=True)
    project_id: Mapped[ProjectFK] = mapped_column(index=True)
    template_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("assessment_templates.id", ondelete="RESTRICT"), index=True
    )
    # Target asset reference
    asset_id: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("assets.id", ondelete="SET NULL"), nullable=True, index=True
    )
    # Assessment metadata
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(TextType)
    kind: Mapped[AssessmentKind] = mapped_column(
        SQLEnum(AssessmentKind, values_callable=enum_values, name="assessment_kind"),
        nullable=False,
        index=True,
    )
    status: Mapped[AssessmentStatus] = mapped_column(
        SQLEnum(AssessmentStatus, values_callable=enum_values, name="assessment_status"),
        default=AssessmentStatus.DRAFT,
        nullable=False,
        index=True,
    )
    # Scope definition (what's in/out of scope)
    scope: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    # Plan snapshot (for reproducibility)
    plan_snapshot: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    # Task run that executes this assessment
    task_run_id: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("task_runs.id", ondelete="SET NULL"), nullable=True, index=True
    )
    # Budget and timing
    budget_usd: Mapped[float | None] = mapped_column(nullable=True)
    budget_used_usd: Mapped[float] = mapped_column(default=0.0, nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Approval tracking
    scope_approved_by: Mapped[str | None] = mapped_column(PG_UUID(as_uuid=False), ForeignKey("users.id", ondelete="SET NULL"))
    scope_approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    plan_approved_by: Mapped[str | None] = mapped_column(PG_UUID(as_uuid=False), ForeignKey("users.id", ondelete="SET NULL"))
    plan_approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Metadata
    tags: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    created_by: Mapped[str] = mapped_column(PG_UUID(as_uuid=False), ForeignKey("users.id", ondelete="SET NULL"))

    # Relationships
    project: Mapped[Project] = relationship()
    template: Mapped[AssessmentTemplate] = relationship()
    asset: Mapped["Asset"] = relationship()
    task_run: Mapped["TaskRun | None"] = relationship()
    findings: Mapped[list["Finding"]] = relationship(back_populates="assessment", cascade="all, delete-orphan")
    reports: Mapped[list["Report"]] = relationship(back_populates="assessment", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_assessments_project_status", "project_id", "status"),
        Index("ix_assessments_template_status", "template_id", "status"),
        Index("ix_assessments_created_by", "created_by"),
    )

    def __repr__(self) -> str:
        return f"<Assessment {self.id} {self.name} {self.status}>"


class Finding(Base, TimestampMixin):
    """A security finding discovered during an assessment."""

    __tablename__ = "findings"

    id: Mapped[UUID7PK]
    org_id: Mapped[OrgFK] = mapped_column(index=True)
    project_id: Mapped[ProjectFK] = mapped_column(index=True)
    assessment_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("assessments.id", ondelete="CASCADE"), index=True
    )
    # Source tracking
    task_run_id: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("task_runs.id", ondelete="SET NULL"), nullable=True, index=True
    )
    node_id: Mapped[str | None] = mapped_column(String(100), nullable=True)  # which node produced this
    attempt_id: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("attempts.id", ondelete="SET NULL"), nullable=True, index=True
    )
    # Finding details
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[str] = mapped_column(TextType, nullable=False)
    severity: Mapped[FindingSeverity] = mapped_column(
        SQLEnum(FindingSeverity, values_callable=enum_values, name="finding_severity"),
        nullable=False,
        index=True,
    )
    status: Mapped[FindingStatus] = mapped_column(
        SQLEnum(FindingStatus, values_callable=enum_values, name="finding_status"),
        default=FindingStatus.AI_PROPOSED,
        nullable=False,
        index=True,
    )
    # Classification
    cwe_id: Mapped[str | None] = mapped_column(String(50), nullable=True, index=True)  # e.g., "CWE-79"
    capec_id: Mapped[str | None] = mapped_column(String(50), nullable=True, index=True)
    cvss_vector: Mapped[str | None] = mapped_column(String(200), nullable=True)
    cvss_score: Mapped[float | None] = mapped_column(nullable=True)
    # Location
    file_path: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    line_start: Mapped[int | None] = mapped_column(nullable=True)
    line_end: Mapped[int | None] = mapped_column(nullable=True)
    function_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # Deduplication
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False, index=True)  # SHA256 of normalized content
    duplicate_of_id: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("findings.id", ondelete="SET NULL"), nullable=True, index=True
    )
    # Verification
    verified_by: Mapped[str | None] = mapped_column(PG_UUID(as_uuid=False), ForeignKey("users.id", ondelete="SET NULL"))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verification_note: Mapped[str | None] = mapped_column(TextType)
    # Triage
    triaged_by: Mapped[str | None] = mapped_column(PG_UUID(as_uuid=False), ForeignKey("users.id", ondelete="SET NULL"))
    triaged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    triage_note: Mapped[str | None] = mapped_column(TextType)
    # Remediation
    remediation_summary: Mapped[str | None] = mapped_column(TextType)
    remediation_effort: Mapped[str | None] = mapped_column(String(50))  # low, medium, high
    remediation_due: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Metadata
    confidence: Mapped[float] = mapped_column(default=0.5, nullable=False)  # 0-1
    tags: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    finding_metadata: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)

    # Relationships
    assessment: Mapped[Assessment] = relationship(back_populates="findings")
    evidence: Mapped[list["Evidence"]] = relationship(back_populates="finding", cascade="all, delete-orphan")
    duplicate_of: Mapped["Finding | None"] = relationship(
        back_populates="duplicate_group", remote_side="Finding.id", foreign_keys="Finding.duplicate_of_id"
    )
    duplicate_group: Mapped[list["Finding"]] = relationship(back_populates="duplicate_of", foreign_keys="Finding.duplicate_of_id")

    __table_args__ = (
        UniqueConstraint("assessment_id", "fingerprint", name="uq_finding_fingerprint"),
        Index("ix_findings_project_status_severity", "project_id", "status", "severity"),
        Index("ix_findings_assessment_status", "assessment_id", "status"),
    )

    def __repr__(self) -> str:
        return f"<Finding {self.id} {self.severity} {self.status} {self.title[:40]}>"


class Evidence(Base, TimestampMixin):
    """Evidence attached to a finding."""

    __tablename__ = "evidence"

    id: Mapped[UUID7PK]
    org_id: Mapped[OrgFK] = mapped_column(index=True)
    finding_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("findings.id", ondelete="CASCADE"), index=True
    )
    type: Mapped[EvidenceType] = mapped_column(
        SQLEnum(EvidenceType, values_callable=enum_values, name="evidence_type"),
        nullable=False,
    )
    # Content (stored or referenced)
    content: Mapped[str | None] = mapped_column(TextType, nullable=True)
    content_hash: Mapped[bytes | None] = mapped_column(nullable=True)  # SHA256
    # Redaction
    redacted_content: Mapped[str | None] = mapped_column(TextType, nullable=True)
    is_redacted: Mapped[bool] = mapped_column(default=False, nullable=False)
    redaction_note: Mapped[str | None] = mapped_column(TextType)
    # External reference
    url: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    mime_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    size_bytes: Mapped[int | None] = mapped_column(nullable=True)
    # Description
    description: Mapped[str | None] = mapped_column(TextType, nullable=True)
    # Ordering
    sort_order: Mapped[int] = mapped_column(default=0, nullable=False)
    uploaded_by: Mapped[str] = mapped_column(PG_UUID(as_uuid=False), ForeignKey("users.id", ondelete="SET NULL"))

    # Relationships
    finding: Mapped[Finding] = relationship(back_populates="evidence")

    __table_args__ = (
        Index("ix_evidence_finding_order", "finding_id", "sort_order"),
    )

    def __repr__(self) -> str:
        return f"<Evidence {self.id} finding={self.finding_id} type={self.type}>"


class Report(Base, TimestampMixin):
    """Assessment report."""

    __tablename__ = "reports"

    id: Mapped[UUID7PK]
    org_id: Mapped[OrgFK] = mapped_column(index=True)
    project_id: Mapped[ProjectFK] = mapped_column(index=True)
    assessment_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("assessments.id", ondelete="CASCADE"), index=True
    )
    # Report details
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    version: Mapped[int] = mapped_column(default=1, nullable=False)
    status: Mapped[ReportStatus] = mapped_column(
        SQLEnum(ReportStatus, values_callable=enum_values, name="report_status"),
        default=ReportStatus.DRAFT,
        nullable=False,
        index=True,
    )
    format: Mapped[ReportFormat] = mapped_column(
        SQLEnum(ReportFormat, values_callable=enum_values, name="report_format"),
        default=ReportFormat.MARKDOWN,
        nullable=False,
    )
    # Content
    content_md: Mapped[str | None] = mapped_column(TextType, nullable=True)
    content_html: Mapped[str | None] = mapped_column(TextType, nullable=True)
    # PDF/DOCX stored as blob reference
    blob_ref: Mapped[str | None] = mapped_column(String(500), nullable=True)
    # Findings included (snapshot of finding IDs at generation time)
    included_finding_ids: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    # Summary stats
    findings_by_severity: Mapped[dict[str, int]] = mapped_column(JSONB, default=dict, nullable=False)
    findings_by_status: Mapped[dict[str, int]] = mapped_column(JSONB, default=dict, nullable=False)
    # Approval
    reviewed_by: Mapped[str | None] = mapped_column(PG_UUID(as_uuid=False), ForeignKey("users.id", ondelete="SET NULL"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approved_by: Mapped[str | None] = mapped_column(PG_UUID(as_uuid=False), ForeignKey("users.id", ondelete="SET NULL"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    released_by: Mapped[str | None] = mapped_column(PG_UUID(as_uuid=False), ForeignKey("users.id", ondelete="SET NULL"))
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Metadata
    generated_by: Mapped[str] = mapped_column(PG_UUID(as_uuid=False), ForeignKey("users.id", ondelete="SET NULL"))
    generation_metadata: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)

    # Relationships
    assessment: Mapped[Assessment] = relationship(back_populates="reports")

    __table_args__ = (
        UniqueConstraint("assessment_id", "version", name="uq_report_version"),
        Index("ix_reports_assessment_status", "assessment_id", "status"),
        Index("ix_reports_project_status", "project_id", "status"),
    )

    def __repr__(self) -> str:
        return f"<Report {self.id} v{self.version} {self.status} {self.title[:40]}>"


class AnalyzerPlugin(Base, TimestampMixin):
    """Pluggable analyzer definition."""

    __tablename__ = "analyzer_plugins"

    id: Mapped[UUID7PK]
    org_id: Mapped[OrgFK] = mapped_column(index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(TextType)
    kind: Mapped[AssessmentKind] = mapped_column(
        SQLEnum(AssessmentKind, values_callable=enum_values, name="assessment_kind"),
        nullable=False,
        index=True,
    )
    # Plugin entry point
    entry_point: Mapped[str] = mapped_column(String(500), nullable=False)  # module:function
    # Configuration schema
    config_schema: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    default_config: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    # Requirements
    required_skills: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    supported_languages: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    # Status
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)
    version: Mapped[str] = mapped_column(String(50), nullable=False)

    __table_args__ = (
        UniqueConstraint("org_id", "name", "version", name="uq_analyzer_plugin"),
        Index("ix_analyzer_plugins_org_kind", "org_id", "kind"),
    )

    def __repr__(self) -> str:
        return f"<AnalyzerPlugin {self.id} {self.name} v{self.version}>"


class ReportSectionKind(StrEnum):
    """Report section types."""

    EXECUTIVE_SUMMARY = "executive_summary"
    SCOPE = "scope"
    METHODOLOGY = "methodology"
    FINDINGS = "findings"
    REMEDIATION = "remediation"
    LIMITATIONS = "limitations"
    APPENDIX = "appendix"
    CUSTOM = "custom"


class FindingOrigin(StrEnum):
    """Origin of a finding."""

    MANUAL = "manual"
    ANALYZER = "analyzer"
    AGENT = "agent"
    IMPORT = "import"


class SeverityBasis(StrEnum):
    """Basis for severity assignment."""

    CVSS_COMPUTED = "cvss_computed"
    ANALYST_SET = "analyst_set"
    POLICY_DEFAULT = "policy_default"


class ConfidenceLevel(StrEnum):
    """Confidence level for findings."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class VerificationStatus(StrEnum):
    """Verification status of a finding."""

    NONE = "none"
    MODEL_AGREE = "model_agree"
    MODEL_DISAGREE = "model_disagree"
    INCONCLUSIVE = "inconclusive"
    HUMAN_CONFIRMED = "human_confirmed"


class FindingLinkType(StrEnum):
    """Type of relationship between findings."""

    DUPLICATE_OF = "duplicate_of"
    RELATED = "related"
    CAUSED_BY = "caused_by"
    BLOCKS = "blocks"
    SAME_ROOT_CAUSE = "same_root_cause"


class ReferenceKind(StrEnum):
    """Kind of external reference."""

    CWE = "cwe"
    CVE = "cve"
    CAPEC = "capec"
    ATTACK = "attack"
    OWASP = "owasp"
    CONTROL = "control"
    ADVISORY = "advisory"
    OTHER = "other"


class VulnRefStatus(StrEnum):
    """Status of a vulnerability reference."""

    ACTIVE = "active"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"


class AssessmentStage(StrEnum):
    """Assessment lifecycle stage."""

    CREATED = "created"
    SCOPE_DEFINED = "scope_defined"
    ASSETS_REGISTERED = "assets_registered"
    INPUTS_VALIDATED = "inputs_validated"
    PLANNING = "planning"
    PLAN_REVIEW = "plan_review"
    ANALYSIS = "analysis"
    EVIDENCE_COLLECTION = "evidence_collection"
    NORMALIZATION = "normalization"
    VERIFICATION = "verification"
    RISK_CLASSIFICATION = "risk_classification"
    REMEDIATION_PLANNING = "remediation_planning"
    APPROVAL = "approval"
    REPORTING = "reporting"
    CLOSED = "closed"
    CANCELLED = "cancelled"


# ============================================================================
# P8: Memory, Debugging, Observability Enums
# ============================================================================

class MemoryLayer(StrEnum):
    """Memory layer/scope (doc 16 §2)."""

    SESSION = "session"       # L1: one NodeAttempt
    PROJECT = "project"       # L3: one project
    USER = "user"             # L4: one user
    TEAM = "team"             # L5: org-level (non-project)


class MemoryKind(StrEnum):
    """Kind of memory record (doc 16 §3)."""

    FACT = "fact"
    DECISION = "decision"
    PREFERENCE = "preference"
    SUMMARY = "summary"
    CONSTRAINT = "constraint"
    OBSERVATION = "observation"
    VERIFIED_FACT = "verified_fact"


class MemoryState(StrEnum):
    """Review state of a memory record (doc 16 §3)."""

    CANDIDATE = "candidate"
    ACTIVE = "active"
    REJECTED = "rejected"
    EXPIRED = "expired"
    DELETED = "deleted"


class MemoryOrigin(StrEnum):
    """Origin of the memory record (doc 16 §3)."""

    HUMAN = "human"
    AGENT = "agent"
    SYSTEM_SUMMARY = "system_summary"


class MemoryConfidence(StrEnum):
    """Confidence level of the memory (doc 16 §3)."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class MemorySensitivity(StrEnum):
    """Sensitivity classification (doc 16 §3)."""

    NORMAL = "normal"
    SENSITIVE = "sensitive"


class DiagnosticSubjectKind(StrEnum):
    """Subject kind for diagnostic reports (doc 18 §4)."""

    TASK_RUN = "task_run"
    NODE_ATTEMPT = "node_attempt"
    PROVIDER = "provider"
    WORKER = "worker"
    SYSTEM = "system"


class DiagnosticReportStatus(StrEnum):
    """Status of a diagnostic report (doc 18 §4)."""

    GENERATED = "generated"
    REVIEWED = "reviewed"


class DiagnosticHypothesisClass(StrEnum):
    """Confidence class for diagnostic hypotheses (doc 18 §3)."""

    CONFIRMED = "confirmed"
    LIKELY = "likely"
    POSSIBLE = "possible"
    UNKNOWN = "unknown"


class DiagnosticHypothesisGeneratedBy(StrEnum):
    """Source of the hypothesis (doc 18 §4)."""

    RULE = "rule"
    LLM = "llm"


class ErrorOccurrenceStatus(StrEnum):
    """Status of an aggregated error occurrence (doc 18 §4)."""

    OPEN = "open"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"


# ============================================================================
# P8: Memory Models (doc 16)
# ============================================================================

class MemoryRecord(Base, TimestampMixin):
    """Memory record with provenance, review state, and retention (doc 16 §3)."""

    __tablename__ = "memory_records"

    id: Mapped[UUID7PK]
    org_id: Mapped[OrgFK] = mapped_column(index=True)
    project_id: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("projects.id", ondelete="CASCADE"), nullable=True, index=True
    )
    user_id: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    layer: Mapped[MemoryLayer] = mapped_column(
        SQLEnum(MemoryLayer, values_callable=enum_values, name="memory_layer"), nullable=False, index=True
    )
    kind: Mapped[MemoryKind] = mapped_column(
        SQLEnum(MemoryKind, values_callable=enum_values, name="memory_kind"), nullable=False, index=True
    )
    title: Mapped[str | None] = mapped_column(String(500), nullable=True)
    body: Mapped[str] = mapped_column(TextType, nullable=False)  # ≤ 8 KB, redacted
    lang: Mapped[str | None] = mapped_column(String(10), nullable=True)
    state: Mapped[MemoryState] = mapped_column(
        SQLEnum(MemoryState, values_callable=enum_values, name="memory_state"),
        default=MemoryState.CANDIDATE,
        nullable=False,
        index=True,
    )
    origin: Mapped[MemoryOrigin] = mapped_column(
        SQLEnum(MemoryOrigin, values_callable=enum_values, name="memory_origin"), nullable=False
    )
    confidence: Mapped[MemoryConfidence] = mapped_column(
        SQLEnum(MemoryConfidence, values_callable=enum_values, name="memory_confidence"),
        default=MemoryConfidence.MEDIUM,
        nullable=False,
    )
    sensitivity: Mapped[MemorySensitivity] = mapped_column(
        SQLEnum(MemorySensitivity, values_callable=enum_values, name="memory_sensitivity"),
        default=MemorySensitivity.NORMAL,
        nullable=False,
    )
    provenance: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    current_version: Mapped[int] = mapped_column(default=1, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    review_due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reviewed_by: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    supersedes_id: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("memory_records.id", ondelete="SET NULL"), nullable=True
    )
    created_by_kind: Mapped[str] = mapped_column(String(20), nullable=False)  # 'human' or 'agent'
    created_by_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("users.id", ondelete="SET NULL"), nullable=False
    )
    row_version: Mapped[int] = mapped_column(default=0, nullable=False)

    # Relationships
    superseded_by: Mapped[list["MemoryRecord"]] = relationship(
        back_populates="supersedes",
        foreign_keys="MemoryRecord.supersedes_id",
    )
    supersedes: Mapped["MemoryRecord | None"] = relationship(
        back_populates="superseded_by",
        remote_side="MemoryRecord.id",
        foreign_keys="MemoryRecord.supersedes_id",
    )
    reviewer: Mapped["User | None"] = relationship(foreign_keys=[reviewed_by])
    creator: Mapped["User | None"] = relationship(foreign_keys=[created_by_id])
    versions: Mapped[list["MemoryVersion"]] = relationship(
        back_populates="memory",
        cascade="all, delete-orphan",
        order_by="MemoryVersion.version_no",
    )
    access_logs: Mapped[list["MemoryAccessLog"]] = relationship(
        back_populates="memory",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        CheckConstraint(
            "layer IN ('session','project','user','team')",
            name="ck_memory_records_layer",
        ),
        CheckConstraint(
            "kind IN ('fact','decision','preference','summary','constraint','observation','verified_fact')",
            name="ck_memory_records_kind",
        ),
        CheckConstraint(
            "state IN ('candidate','active','rejected','expired','deleted')",
            name="ck_memory_records_state",
        ),
        CheckConstraint(
            "origin IN ('human','agent','system_summary')",
            name="ck_memory_records_origin",
        ),
        CheckConstraint(
            "confidence IN ('low','medium','high')",
            name="ck_memory_records_confidence",
        ),
        CheckConstraint(
            "sensitivity IN ('normal','sensitive')",
            name="ck_memory_records_sensitivity",
        ),
        # Exactly one of project_id, user_id, or org-level (team) per layer
        CheckConstraint(
            "(layer = 'session' AND project_id IS NOT NULL AND user_id IS NULL) OR "
            "(layer = 'project' AND project_id IS NOT NULL AND user_id IS NULL) OR "
            "(layer = 'user' AND user_id IS NOT NULL AND project_id IS NULL) OR "
            "(layer = 'team' AND project_id IS NULL AND user_id IS NULL)",
            name="ck_memory_records_layer_scope",
        ),
        Index("ix_memory_records_project_state_kind", "project_id", "state", "kind"),
        Index("ix_memory_records_user_state", "user_id", "state"),
        Index("ix_memory_records_expires_at_active", "expires_at"),
        # FTS via pgvector handled separately (doc 14)
    )

    def __repr__(self) -> str:
        return f"<MemoryRecord {self.id} layer={self.layer} kind={self.kind} state={self.state}>"


class MemoryVersion(Base, TimestampMixin):
    """Append-only version history for memory records (doc 16 §3)."""

    __tablename__ = "memory_versions"

    id: Mapped[UUID7PK]
    memory_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("memory_records.id", ondelete="CASCADE"), index=True
    )
    version_no: Mapped[int] = mapped_column(nullable=False)
    body: Mapped[str] = mapped_column(TextType, nullable=False)
    changed_by: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("users.id", ondelete="SET NULL"), nullable=False
    )
    change_note: Mapped[str | None] = mapped_column(TextType, nullable=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relationships
    memory: Mapped[MemoryRecord] = relationship(back_populates="versions")
    changer: Mapped["User | None"] = relationship()

    __table_args__ = (
        UniqueConstraint("memory_id", "version_no", name="uq_memory_version"),
    )

    def __repr__(self) -> str:
        return f"<MemoryVersion {self.memory_id} v{self.version_no}>"


class MemoryAccessLog(Base, TimestampMixin):
    """Access log for memory records — supports auditing and poisoned-memory detection (doc 16 §3)."""

    __tablename__ = "memory_access_logs"

    id: Mapped[UUID7PK]
    memory_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("memory_records.id", ondelete="CASCADE"), index=True
    )
    accessor_kind: Mapped[str] = mapped_column(String(20), nullable=False)  # 'human', 'agent', 'system'
    accessor_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("users.id", ondelete="SET NULL"), nullable=False
    )
    attempt_id: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("attempts.id", ondelete="SET NULL"), nullable=True
    )
    purpose: Mapped[str | None] = mapped_column(String(100), nullable=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)

    # Relationships
    memory: Mapped[MemoryRecord] = relationship(back_populates="access_logs")
    accessor: Mapped["User | None"] = relationship()
    attempt: Mapped["Attempt | None"] = relationship()

    __table_args__ = (
        Index("ix_memory_access_logs_memory_ts", "memory_id", "ts"),
        Index("ix_memory_access_logs_accessor_ts", "accessor_id", "ts"),
    )

    def __repr__(self) -> str:
        return f"<MemoryAccessLog {self.id} memory={self.memory_id} accessor={self.accessor_id}>"


# ============================================================================
# P8: Diagnostics Models (doc 18)
# ============================================================================

class DiagnosticReport(Base, TimestampMixin):
    """Diagnostic report for a failure event (doc 18 §4)."""

    __tablename__ = "diagnostic_reports"

    id: Mapped[UUID7PK]
    org_id: Mapped[OrgFK] = mapped_column(index=True)
    project_id: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    subject_kind: Mapped[DiagnosticSubjectKind] = mapped_column(
        SQLEnum(DiagnosticSubjectKind, values_callable=enum_values, name="diagnostic_subject_kind"),
        nullable=False,
        index=True,
    )
    subject_id: Mapped[str] = mapped_column(PG_UUID(as_uuid=False), nullable=False, index=True)
    trigger: Mapped[str] = mapped_column(String(200), nullable=False)  # e.g., 'attempt_failed', 'provider_5xx'
    status: Mapped[DiagnosticReportStatus] = mapped_column(
        SQLEnum(DiagnosticReportStatus, values_callable=enum_values, name="diagnostic_report_status"),
        default=DiagnosticReportStatus.GENERATED,
        nullable=False,
    )
    summary_user: Mapped[str | None] = mapped_column(TextType, nullable=True)  # Plain language for users
    summary_dev: Mapped[str | None] = mapped_column(TextType, nullable=True)  # Technical detail for devs
    context_hash: Mapped[bytes | None] = mapped_column(nullable=True)  # bytea for hash of context bundle
    rules_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relationships
    hypotheses: Mapped[list["DiagnosticHypothesis"]] = relationship(
        back_populates="report",
        cascade="all, delete-orphan",
        order_by="DiagnosticHypothesis.rank",
    )

    __table_args__ = (
        Index("ix_diagnostic_reports_subject", "subject_kind", "subject_id"),
        Index("ix_diagnostic_reports_project_created", "project_id", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<DiagnosticReport {self.id} subject={self.subject_kind}:{self.subject_id}>"


class DiagnosticHypothesis(Base, TimestampMixin):
    """A single hypothesis within a diagnostic report (doc 18 §4)."""

    __tablename__ = "diagnostic_hypotheses"

    id: Mapped[UUID7PK]
    report_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("diagnostic_reports.id", ondelete="CASCADE"), index=True
    )
    rank: Mapped[int] = mapped_column(nullable=False)
    statement: Mapped[str] = mapped_column(TextType, nullable=False)
    hypothesis_class: Mapped[DiagnosticHypothesisClass] = mapped_column(
        SQLEnum(DiagnosticHypothesisClass, values_callable=enum_values, name="diagnostic_hypothesis_class"),
        nullable=False,
    )
    generated_by: Mapped[DiagnosticHypothesisGeneratedBy] = mapped_column(
        SQLEnum(DiagnosticHypothesisGeneratedBy, values_callable=enum_values, name="diagnostic_hypothesis_generated_by"),
        nullable=False,
    )
    rule_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    evidence: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, nullable=False)
    missing_evidence: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, nullable=False)
    recommendation: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)

    # Relationships
    report: Mapped[DiagnosticReport] = relationship(back_populates="hypotheses")

    __table_args__ = (
        CheckConstraint(
            "hypothesis_class IN ('confirmed','likely','possible','unknown')",
            name="ck_diagnostic_hypotheses_class",
        ),
        CheckConstraint(
            "generated_by IN ('rule','llm')",
            name="ck_diagnostic_hypotheses_generated_by",
        ),
        # DB constraint: confirmed/likely must come from rule with evidence
        # Note: jsonb_array_length is PostgreSQL-specific; in SQLite we rely on app-level validation
        CheckConstraint(
            "(hypothesis_class IN ('confirmed','likely') AND generated_by = 'rule' AND rule_id IS NOT NULL) OR "
            "(hypothesis_class IN ('possible','unknown'))",
            name="ck_diagnostic_hypotheses_confirmed_from_rule",
        ),
        UniqueConstraint("report_id", "rank", name="uq_diagnostic_hypothesis_rank"),
    )

    def __repr__(self) -> str:
        return f"<DiagnosticHypothesis {self.id} report={self.report_id} rank={self.rank} class={self.hypothesis_class}>"


class ErrorOccurrence(Base, TimestampMixin):
    """Aggregated error occurrence for admin views (doc 18 §4)."""

    __tablename__ = "error_occurrences"

    id: Mapped[UUID7PK]
    fingerprint: Mapped[bytes] = mapped_column(nullable=False, index=True)  # kind + normalized message + module
    first_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    last_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    count: Mapped[int] = mapped_column(default=1, nullable=False)
    sample_attempt_id: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("attempts.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[ErrorOccurrenceStatus] = mapped_column(
        SQLEnum(ErrorOccurrenceStatus, values_callable=enum_values, name="error_occurrence_status"),
        default=ErrorOccurrenceStatus.OPEN,
        nullable=False,
        index=True,
    )
    error_class: Mapped[str] = mapped_column(String(50), nullable=False, index=True)  # e.g., 'provider', 'runtime'
    error_kind: Mapped[str] = mapped_column(String(100), nullable=False, index=True)  # e.g., 'rate_limited', 'context_overflow'
    module: Mapped[str | None] = mapped_column(String(100), nullable=True)
    normalized_message: Mapped[str] = mapped_column(TextType, nullable=False)
    context_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)  # additional context for grouping

    __table_args__ = (
        UniqueConstraint("fingerprint", name="uq_error_occurrence_fingerprint"),
        Index("ix_error_occurrences_class_status", "error_class", "status"),
    )

    def __repr__(self) -> str:
        return f"<ErrorOccurrence {self.id} class={self.error_class} kind={self.error_kind} count={self.count}>"


class ReportSection(Base, TimestampMixin):
    """Report section - a versioned section of a report."""

    __tablename__ = "report_sections"

    id: Mapped[UUID7PK]
    org_id: Mapped[OrgFK] = mapped_column(index=True)
    report_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("reports.id", ondelete="CASCADE"), index=True
    )
    version_no: Mapped[int] = mapped_column(nullable=False)
    position: Mapped[int] = mapped_column(nullable=False)
    kind: Mapped[ReportSectionKind] = mapped_column(
        SQLEnum(ReportSectionKind, values_callable=enum_values, name="report_section_kind"),
        nullable=False,
    )
    body_markdown: Mapped[str | None] = mapped_column(TextType, nullable=True)
    generated_by_kind: Mapped[str] = mapped_column(String(20), nullable=False)  # 'human' or 'agent'
    reviewed_by: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    # Relationships
    report: Mapped[Report] = relationship()
    reviewer: Mapped["User | None"] = relationship()

    __table_args__ = (
        UniqueConstraint("report_id", "version_no", "position", name="uq_report_section_position"),
    )

    def __repr__(self) -> str:
        return f"<ReportSection {self.id} report={self.report_id} v{self.version_no} pos={self.position}>"


class FindingVersion(Base, TimestampMixin):
    """Version history for findings."""

    __tablename__ = "finding_versions"

    id: Mapped[UUID7PK]
    finding_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("findings.id", ondelete="CASCADE"), index=True
    )
    version_no: Mapped[int] = mapped_column(nullable=False)
    changed_by_kind: Mapped[str] = mapped_column(String(20), nullable=False)
    changed_by_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("users.id", ondelete="SET NULL"), nullable=False
    )
    change_type: Mapped[str] = mapped_column(String(50), nullable=False)
    diff: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    note: Mapped[str | None] = mapped_column(TextType, nullable=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relationships
    finding: Mapped[Finding] = relationship()
    changed_by: Mapped["User | None"] = relationship()

    __table_args__ = (
        UniqueConstraint("finding_id", "version_no", name="uq_finding_version"),
    )

    def __repr__(self) -> str:
        return f"<FindingVersion {self.id} finding={self.finding_id} v{self.version_no}>"


class FindingReference(Base, TimestampMixin):
    """External reference linked to a finding."""

    __tablename__ = "finding_references"

    id: Mapped[UUID7PK]
    finding_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("findings.id", ondelete="CASCADE"), index=True
    )
    ref_kind: Mapped[ReferenceKind] = mapped_column(
        SQLEnum(ReferenceKind, values_callable=enum_values, name="reference_kind"), nullable=False
    )
    ref_id: Mapped[str] = mapped_column(String(100), nullable=False)
    concept_id: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("knowledge_concepts.id", ondelete="SET NULL"), nullable=True
    )
    verified: Mapped[bool] = mapped_column(default=False, nullable=False)

    # Relationships
    finding: Mapped[Finding] = relationship()
    concept: Mapped["KnowledgeConcept | None"] = relationship()

    __table_args__ = (
        UniqueConstraint("finding_id", "ref_kind", "ref_id", name="uq_finding_reference"),
        Index("ix_finding_references_concept_id", "concept_id"),
    )

    def __repr__(self) -> str:
        return f"<FindingReference {self.finding_id} {self.ref_kind}:{self.ref_id}>"


class FindingLink(Base, TimestampMixin):
    """Relationship between two findings."""

    __tablename__ = "finding_links"

    id: Mapped[UUID7PK]
    finding_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("findings.id", ondelete="CASCADE"), index=True
    )
    related_finding_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("findings.id", ondelete="CASCADE"), index=True
    )
    link_type: Mapped[FindingLinkType] = mapped_column(
        SQLEnum(FindingLinkType, values_callable=enum_values, name="finding_link_type"),
        nullable=False,
    )
    created_by: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("users.id", ondelete="SET NULL"), nullable=False
    )
    confidence: Mapped[float] = mapped_column(default=0.5, nullable=False)

    # Relationships
    finding: Mapped[Finding] = relationship(foreign_keys=[finding_id])
    related_finding: Mapped[Finding] = relationship(foreign_keys=[related_finding_id])
    creator: Mapped["User | None"] = relationship()

    __table_args__ = (
        UniqueConstraint("finding_id", "related_finding_id", "link_type", name="uq_finding_link"),
    )

    def __repr__(self) -> str:
        return f"<FindingLink {self.finding_id} {self.link_type} {self.related_finding_id}>"


class VulnerabilityReference(Base, TimestampMixin):
    """Org-level curated cache of external vulnerability IDs."""

    __tablename__ = "vulnerability_references"

    id: Mapped[UUID7PK]
    org_id: Mapped[OrgFK] = mapped_column(index=True)
    kind: Mapped[ReferenceKind] = mapped_column(
        SQLEnum(ReferenceKind, values_callable=enum_values, name="reference_kind"), nullable=False
    )
    external_id: Mapped[str] = mapped_column(String(100), nullable=False)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    summary_short: Mapped[str | None] = mapped_column(TextType, nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    modified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cvss_records: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, nullable=False)
    affected: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, nullable=False)
    status: Mapped[VulnRefStatus] = mapped_column(
        SQLEnum(VulnRefStatus, values_callable=enum_values, name="vuln_ref_status"),
        default=VulnRefStatus.ACTIVE,
        nullable=False,
    )
    source_id: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("knowledge_sources.id", ondelete="SET NULL"), nullable=True
    )
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    concept_id: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("knowledge_concepts.id", ondelete="SET NULL"), nullable=True
    )

    # Relationships
    source: Mapped["KnowledgeSource | None"] = relationship()
    concept: Mapped["KnowledgeConcept | None"] = relationship()

    __table_args__ = (
        UniqueConstraint("org_id", "kind", "external_id", name="uq_vulnerability_reference"),
    )

    def __repr__(self) -> str:
        return f"<VulnerabilityReference {self.org_id} {self.kind}:{self.external_id}>"


class FindingTaskLink(Base, TimestampMixin):
    """Links a finding to the task run/node/attempt that produced it."""

    __tablename__ = "finding_task_links"

    id: Mapped[UUID7PK]
    finding_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("findings.id", ondelete="CASCADE"), index=True
    )
    task_run_id: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("task_runs.id", ondelete="SET NULL"), nullable=True
    )
    node_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    attempt_id: Mapped[str | None] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("attempts.id", ondelete="SET NULL"), nullable=True
    )

    # Relationships
    finding: Mapped[Finding] = relationship()
    task_run: Mapped["TaskRun | None"] = relationship()
    attempt: Mapped["Attempt | None"] = relationship()

    __table_args__ = (
        UniqueConstraint("finding_id", "task_run_id", "node_id", "attempt_id", name="uq_finding_task_link"),
    )

    def __repr__(self) -> str:
        return f"<FindingTaskLink {self.finding_id} task_run={self.task_run_id} node={self.node_id}>"


class AssessmentStageLog(Base, TimestampMixin):
    """Audit log of assessment stage transitions."""

    __tablename__ = "assessment_stage_logs"

    id: Mapped[UUID7PK]
    assessment_id: Mapped[str] = mapped_column(
        PG_UUID(as_uuid=False), ForeignKey("assessments.id", ondelete="CASCADE"), index=True
    )
    from_stage: Mapped[AssessmentStage | None] = mapped_column(
        SQLEnum(AssessmentStage, values_callable=enum_values, name="assessment_stage"), nullable=True
    )
    to_stage: Mapped[AssessmentStage] = mapped_column(
        SQLEnum(AssessmentStage, values_callable=enum_values, name="assessment_stage"), nullable=False
    )
    actor_kind: Mapped[str] = mapped_column(String(20), nullable=False)
    actor_id: Mapped[str] = mapped_column(PG_UUID(as_uuid=False), ForeignKey("users.id", ondelete="SET NULL"), nullable=False)
    guard_results: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relationships
    assessment: Mapped[Assessment] = relationship()
    actor: Mapped["User | None"] = relationship()

    __table_args__ = ()

    def __repr__(self) -> str:
        return f"<AssessmentStageLog {self.assessment_id} {self.from_stage} -> {self.to_stage}>"