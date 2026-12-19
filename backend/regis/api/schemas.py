"""API request/response schemas."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Literal, TypeVar
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

T = TypeVar("T")


class ProjectBase(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    slug: str = Field(min_length=1, max_length=100, pattern=r"^[a-z0-9-]+$")
    description: str | None = Field(default=None, max_length=1000)
    budget_usd: float | None = Field(default=None, ge=0)
    settings: dict[str, Any] = Field(default_factory=dict)


class ProjectCreate(ProjectBase):
    pass


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    slug: str | None = Field(default=None, min_length=1, max_length=100, pattern=r"^[a-z0-9-]+$")
    description: str | None = Field(default=None, max_length=1000)
    budget_usd: float | None = Field(default=None, ge=0)
    settings: dict[str, Any] | None = None
    is_active: bool | None = None


class ProjectRead(ProjectBase):
    id: UUID
    owner_id: UUID
    budget_used_usd: float
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class OrganizationBase(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    slug: str = Field(min_length=1, max_length=100, pattern=r"^[a-z0-9-]+$")
    settings: dict[str, Any] = Field(default_factory=dict)


class OrganizationCreate(OrganizationBase):
    pass


class OrganizationUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    slug: str | None = Field(default=None, min_length=1, max_length=100, pattern=r"^[a-z0-9-]+$")
    settings: dict[str, Any] | None = None
    status: str | None = Field(default=None, pattern=r"^(active|inactive|suspended)$")


class OrganizationRead(OrganizationBase):
    id: UUID
    status: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class MembershipBase(BaseModel):
    user_id: UUID
    role: str = Field(min_length=1, max_length=50)


class MembershipCreate(MembershipBase):
    pass


class MembershipUpdate(BaseModel):
    role: str | None = Field(default=None, min_length=1, max_length=50)


class MembershipRead(MembershipBase):
    id: UUID
    org_id: UUID
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class UserBase(BaseModel):
    email: EmailStr
    full_name: str | None = Field(default=None, max_length=200)


class UserCreate(UserBase):
    password: str = Field(min_length=8, max_length=128)


class UserUpdate(BaseModel):
    email: EmailStr | None = None
    full_name: str | None = Field(default=None, max_length=200)
    is_active: bool | None = None
    is_superuser: bool | None = None


class UserRead(UserBase):
    id: UUID
    is_active: bool
    is_superuser: bool
    last_login_at: datetime | None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class APIKeyBase(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    scopes: dict[str, Any] = Field(default_factory=dict)
    expires_at: datetime | None = None


class APIKeyCreate(APIKeyBase):
    pass


class APIKeyRead(APIKeyBase):
    id: UUID
    project_id: UUID
    user_id: UUID
    prefix: str
    last_used_at: datetime | None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class APIKeyCreateResponse(APIKeyRead):
    """Response for API key creation - includes the raw key (only shown once)."""
    key: str


class APIKeyUpdate(BaseModel):
    is_active: bool


class ProjectMemberBase(BaseModel):
    user_id: UUID
    role: str = Field(min_length=1, max_length=50)
    scopes: dict[str, Any] = Field(default_factory=dict)


class ProjectMemberCreate(ProjectMemberBase):
    pass


class ProjectMemberUpdate(BaseModel):
    role: str | None = Field(default=None, min_length=1, max_length=50)
    scopes: dict[str, Any] | None = None


class ProjectMemberRead(ProjectMemberBase):
    id: UUID
    project_id: UUID
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class AuditLogRead(BaseModel):
    id: UUID
    project_id: UUID | None
    user_id: UUID | None
    action: str
    resource_type: str | None
    resource_id: str | None
    details: dict[str, Any]
    ip_address: str | None
    user_agent: str | None
    created_at: datetime

    class Config:
        from_attributes = True


class ScopeStatus(str, Enum):
    DRAFT = "draft"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPIRED = "expired"
    SUPERSEDED = "superseded"


class ApprovalStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPIRED = "expired"
    CONSUMED = "consumed"
    SUPERSEDED = "superseded"


class ProjectScopeBase(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=1000)
    scope_definition: dict[str, Any] = Field(default_factory=dict)
    expires_at: datetime | None = None


class ProjectScopeCreate(ProjectScopeBase):
    pass


class ProjectScopeUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=1000)
    scope_definition: dict[str, Any] | None = None
    expires_at: datetime | None = None


class ProjectScopeRead(ProjectScopeBase):
    id: UUID
    project_id: UUID
    version: int
    status: ScopeStatus
    approved_at: datetime | None
    approved_by: UUID | None
    superseded_by: UUID | None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ApprovalRequestBase(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    action_hash: str = Field(min_length=64, max_length=64)
    policy_ref: str | None = Field(default=None, max_length=100)
    request_metadata: dict[str, Any] = Field(default_factory=dict)
    scope_id: str | None = None
    expires_at: datetime | None = None


class ApprovalRequestCreate(ApprovalRequestBase):
    pass


class ApprovalRequestUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    expires_at: datetime | None = None


class ApprovalRequestRead(ApprovalRequestBase):
    id: UUID
    project_id: UUID
    requested_by: UUID
    approved_by: UUID | None
    status: ApprovalStatus
    decision_reason: str | None
    decided_at: datetime | None
    superseded_by: UUID | None
    consumed_at: datetime | None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class AuditVerificationRead(BaseModel):
    id: UUID
    project_id: UUID | None
    verification_type: str
    status: str
    started_at: datetime | None
    completed_at: datetime | None
    logs_checked: int
    logs_verified: int
    logs_failed: int
    error_details: dict[str, Any]
    triggered_by: UUID | None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class IdempotencyKeyRead(BaseModel):
    id: UUID
    project_id: UUID
    request_hash: str
    status_code: int
    response_body: dict[str, Any]
    created_at: datetime
    expires_at: datetime

    class Config:
        from_attributes = True


class PaginatedResponse[T](BaseModel):
    items: list[T]
    total: int
    page: int
    page_size: int
    total_pages: int


class HealthResponse(BaseModel):
    status: Literal["healthy", "degraded", "unhealthy"]
    version: str
    database: Literal["connected", "disconnected"]
    redis: Literal["connected", "disconnected"]


# ============================================================================
# Dictionary / Knowledge / Search Schemas
# ============================================================================

class KnowledgeSourceKind(str, Enum):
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


class KnowledgeSourceReliability(str, Enum):
    AUTHORITATIVE = "authoritative"
    REPUTABLE = "reputable"
    COMMUNITY = "community"
    UNVERIFIED = "unverified"


class KnowledgeSourceStatus(str, Enum):
    ACTIVE = "active"
    SUPERSEDED = "superseded"
    RETIRED = "retired"


class KnowledgeSourceBase(BaseModel):
    kind: KnowledgeSourceKind
    title: str = Field(min_length=1, max_length=500)
    publisher: str | None = Field(default=None, max_length=300)
    url: str | None = Field(default=None, max_length=1000)
    identifier: str | None = Field(default=None, max_length=100)
    published_at: datetime | None = None
    license: str | None = Field(default=None, max_length=100)
    redistribution_allowed: bool = False
    reliability: KnowledgeSourceReliability = KnowledgeSourceReliability.UNVERIFIED


class KnowledgeSourceCreate(KnowledgeSourceBase):
    pass


class KnowledgeSourceUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=500)
    publisher: str | None = Field(default=None, max_length=300)
    url: str | None = Field(default=None, max_length=1000)
    license: str | None = Field(default=None, max_length=100)
    redistribution_allowed: bool | None = None
    reliability: KnowledgeSourceReliability | None = None
    status: KnowledgeSourceStatus | None = None
    last_verified_at: datetime | None = None


class KnowledgeSourceRead(KnowledgeSourceBase):
    id: UUID
    org_id: UUID
    retrieved_at: datetime
    last_verified_at: datetime | None
    content_sha256: str | None = None
    snapshot_ref: str | None = None
    status: KnowledgeSourceStatus
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class KnowledgeScope(str, Enum):
    GLOBAL_CURATED = "global_curated"
    ORG_PRIVATE = "org_private"


class ConceptKind(str, Enum):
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


class ConceptStatus(str, Enum):
    CANDIDATE = "candidate"
    IN_REVIEW = "in_review"
    PUBLISHED = "published"
    DEPRECATED = "deprecated"
    REJECTED = "rejected"


class ConceptOrigin(str, Enum):
    HUMAN = "human"
    IMPORT = "import"
    AI_DRAFT = "ai_draft"


class ConceptTermKind(str, Enum):
    PREFERRED = "preferred"
    ALTERNATIVE = "alternative"
    ABBREVIATION = "abbreviation"
    TRANSLITERATION = "transliteration"
    DEPRECATED = "deprecated"


class ConceptTermLang(str, Enum):
    EN = "en"
    FA = "fa"


class ConceptTermBase(BaseModel):
    lang: ConceptTermLang
    text: str = Field(min_length=1, max_length=500)
    kind: ConceptTermKind = ConceptTermKind.ALTERNATIVE
    usage_note: str | None = None
    source_id: UUID | None = None


class ConceptTermCreate(ConceptTermBase):
    pass


class ConceptTermRead(ConceptTermBase):
    id: UUID
    concept_id: UUID
    text_normalized: str

    class Config:
        from_attributes = True


class ConceptVersionStatus(str, Enum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    APPROVED = "approved"
    REJECTED = "rejected"
    SUPERSEDED = "superseded"


class ConceptVersionCreatedBy(str, Enum):
    USER = "user"
    IMPORT = "import"
    AGENT = "agent"


class ConceptVersionBase(BaseModel):
    original_definition: str | None = None
    original_definition_source_id: UUID | None = None
    explanation_en: str | None = None
    explanation_fa: str | None = None
    technical_explanation: str | None = None
    practical_context: str | None = None
    examples: dict[str, Any] = Field(default_factory=dict)
    change_summary: str | None = None
    created_by_kind: ConceptVersionCreatedBy
    status: ConceptVersionStatus = ConceptVersionStatus.DRAFT


class ConceptVersionCreate(ConceptVersionBase):
    pass


class ConceptVersionRead(ConceptVersionBase):
    id: UUID
    concept_id: UUID
    version_no: int
    approved_at: datetime | None
    content_hash: str | None = None
    created_by_id: UUID | None = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class KnowledgeConceptBase(BaseModel):
    scope: KnowledgeScope = KnowledgeScope.ORG_PRIVATE
    slug: str = Field(min_length=1, max_length=200, pattern=r"^[a-z0-9_-]+$")
    category: str | None = Field(default=None, max_length=100)
    concept_kind: ConceptKind = ConceptKind.TERM
    external_ids: dict[str, Any] = Field(default_factory=dict)
    canonical_key: str = Field(min_length=1, max_length=300)


class KnowledgeConceptCreate(KnowledgeConceptBase):
    initial_version: dict[str, Any] | None = None
    initial_terms: list[ConceptTermCreate] | None = None


class KnowledgeConceptUpdate(BaseModel):
    scope: KnowledgeScope | None = None
    slug: str | None = Field(default=None, min_length=1, max_length=200, pattern=r"^[a-z0-9_-]+$")
    category: str | None = Field(default=None, max_length=100)
    concept_kind: ConceptKind | None = None
    external_ids: dict[str, Any] | None = None
    canonical_key: str | None = Field(default=None, min_length=1, max_length=300)
    status: ConceptStatus | None = None
    current_version_id: UUID | None = None


class KnowledgeConceptRead(KnowledgeConceptBase):
    id: UUID
    org_id: UUID
    status: ConceptStatus
    origin: ConceptOrigin
    current_version_id: UUID | None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class KnowledgeConceptDetail(KnowledgeConceptRead):
    current_version: ConceptVersionRead | None = None
    terms: list[ConceptTermRead] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)


class RelationshipType(str, Enum):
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


class RelationshipConfidence(str, Enum):
    AUTHORITATIVE = "authoritative"
    CURATED = "curated"
    SUGGESTED = "suggested"


class RelationshipStatus(str, Enum):
    SUGGESTED = "suggested"
    APPROVED = "approved"
    REJECTED = "rejected"


class ConceptRelationshipBase(BaseModel):
    to_concept_id: UUID
    rel_type: RelationshipType
    directed: bool = True
    source_id: UUID | None = None
    confidence: RelationshipConfidence = RelationshipConfidence.SUGGESTED
    created_by_kind: ConceptVersionCreatedBy


class ConceptRelationshipCreate(ConceptRelationshipBase):
    pass


class ConceptRelationshipRead(ConceptRelationshipBase):
    id: UUID
    from_concept_id: UUID
    status: RelationshipStatus
    reviewed_by: UUID | None = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ReviewTaskKind(str, Enum):
    NEW_CONCEPT = "new_concept"
    EDIT = "edit"
    TRANSLATION = "translation"
    RELATIONSHIP = "relationship"
    DUPLICATE_MERGE = "duplicate_merge"
    CONFLICT = "conflict"
    OUTDATED_CHECK = "outdated_check"


class ReviewTaskState(str, Enum):
    OPEN = "open"
    CLAIMED = "claimed"
    CHANGES_REQUESTED = "changes_requested"
    APPROVED = "approved"
    REJECTED = "rejected"
    ESCALATED = "escalated"


class ReviewTaskRead(BaseModel):
    id: UUID
    concept_version_id: UUID | None
    relationship_id: UUID | None
    kind: ReviewTaskKind
    state: ReviewTaskState
    assigned_to: UUID | None
    required_roles: list[str]
    opened_by_kind: ConceptVersionCreatedBy
    due_at: datetime | None
    decision_note: str | None
    decided_by: UUID | None
    decided_at: datetime | None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class KnowledgeFlagKind(str, Enum):
    POSSIBLE_DUPLICATE = "possible_duplicate"
    CONFLICTING_DEFINITION = "conflicting_definition"
    OUTDATED = "outdated"
    BROKEN_REFERENCE = "broken_reference"
    LICENSE_ISSUE = "license_issue"


class KnowledgeFlagState(str, Enum):
    OPEN = "open"
    RESOLVED = "resolved"
    DISMISSED = "dismissed"


class KnowledgeFlagRead(BaseModel):
    id: UUID
    concept_id: UUID
    kind: KnowledgeFlagKind
    details: dict[str, Any]
    state: KnowledgeFlagState
    detected_by: str
    detected_at: datetime
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class EmbeddingOwnerKind(str, Enum):
    CONCEPT_VERSION = "concept_version"
    FINDING = "finding"
    MEMORY_RECORD = "memory_record"
    DOCUMENT_CHUNK = "document_chunk"
    EVIDENCE = "evidence"


class EmbeddingStatus(str, Enum):
    CURRENT = "current"
    STALE = "stale"
    DELETED = "deleted"


class EmbeddingRead(BaseModel):
    id: UUID
    org_id: UUID
    project_id: UUID | None
    owner_kind: EmbeddingOwnerKind
    owner_id: UUID
    chunk_no: int
    embedding_model: str
    dimension: int
    lang: str | None
    status: EmbeddingStatus
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class CitationValidationResult(BaseModel):
    version_id: UUID
    total_citations: int
    valid_citations: int
    invalid_citations: int
    missing_sources: list[str]
    broken_links: list[str]
    issues: list[str]

    class Config:
        from_attributes = True


# --- Search Schemas ---

class SearchRequest(BaseModel):
    q: str = Field(min_length=1, max_length=500)
    org_id: UUID | None = None
    project_id: UUID | None = None
    kinds: list[ConceptKind] | None = None
    categories: list[str] | None = None
    scope: KnowledgeScope | None = None
    include_semantic: bool = True
    include_keyword: bool = True
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)
    min_score: float = Field(default=0.0, ge=0.0, le=1.0)


class SearchResultItem(BaseModel):
    concept_id: UUID
    concept_slug: str
    concept_kind: ConceptKind
    category: str | None
    scope: KnowledgeScope
    status: ConceptStatus
    matched_terms: list[str]
    best_match_text: str
    best_match_lang: str
    keyword_score: float | None = None
    semantic_score: float | None = None
    combined_score: float
    current_version: ConceptVersionRead | None = None
    snippet: str | None = None


class SearchResponse(BaseModel):
    items: list[SearchResultItem]
    total: int
    took_ms: int
    query: str


class DictionarySuggestionRequest(BaseModel):
    org_id: UUID
    prefix: str = Field(min_length=1, max_length=100)
    lang: ConceptTermLang = ConceptTermLang.EN
    limit: int = Field(default=10, ge=1, le=50)
    kinds: list[ConceptKind] | None = None
    categories: list[str] | None = None


class DictionarySuggestionItem(BaseModel):
    concept_id: UUID
    concept_slug: str
    concept_kind: ConceptKind
    term_text: str
    term_lang: ConceptTermLang
    term_kind: ConceptTermKind
    category: str | None
    scope: KnowledgeScope


class DictionarySuggestionResponse(BaseModel):
    items: list[DictionarySuggestionItem]


# Chat Completion Schemas (OpenAI-compatible)
class ChatMessage(BaseModel):
    role: Literal["system", "user", "assistant", "tool"]
    content: str | list[dict[str, Any]] = ""
    name: str | None = None
    tool_calls: list[dict[str, Any]] | None = None
    tool_call_id: str | None = None


class ChatCompletionRequest(BaseModel):
    model: str
    messages: list[ChatMessage]
    temperature: float | None = Field(default=None, ge=0, le=2)
    top_p: float | None = Field(default=None, ge=0, le=1)
    max_tokens: int | None = Field(default=None, ge=1)
    stream: bool = False
    stop: list[str] | str | None = None
    presence_penalty: float | None = Field(default=None, ge=-2, le=2)
    frequency_penalty: float | None = Field(default=None, ge=-2, le=2)
    response_format: dict[str, Any] | None = None
    tools: list[dict[str, Any]] | None = None
    tool_choice: str | dict[str, Any] | None = None
    user: str | None = None


class Choice(BaseModel):
    index: int
    message: ChatMessage
    finish_reason: str | None = None


class ChoiceDelta(BaseModel):
    index: int
    delta: dict[str, Any]
    finish_reason: str | None = None


class Usage(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class ChatCompletionResponse(BaseModel):
    id: str
    object: str = "chat.completion"
    created: int
    model: str
    choices: list[Choice]
    usage: Usage
    system_fingerprint: str | None = None


class ChatCompletionChunk(BaseModel):
    id: str
    object: str = "chat.completion.chunk"
    created: int
    model: str
    choices: list[ChoiceDelta]
    usage: Usage | None = None


class ModelsResponse(BaseModel):
    object: str = "list"
    data: list[dict[str, Any]]


# Usage and Budget Schemas
class UsageSummaryRequest(BaseModel):
    project_id: str
    start_date: datetime | None = None
    end_date: datetime | None = None


class UsageByModel(BaseModel):
    model: str
    tokens: int
    cost_usd: float
    requests: int


class UsageByProvider(BaseModel):
    provider: str
    tokens: int
    cost_usd: float
    requests: int


class UsageSummary(BaseModel):
    project_id: str
    period: dict[str, str | None]
    summary: dict[str, Any]
    by_model: list[UsageByModel]
    by_provider: list[UsageByProvider]


class ProjectBudgetRead(BaseModel):
    project_id: str
    total_budget_usd: float | None = None
    monthly_budget_usd: float | None = None
    daily_budget_usd: float | None = None
    alert_threshold_pct: float = 80.0
    alert_webhook_url: str | None = None
    current_month_spent_usd: float = 0.0
    current_day_spent_usd: float = 0.0
    last_month_reset: datetime | None = None
    last_day_reset: datetime | None = None
    is_exceeded: bool = False
    exceeded_message: str | None = None


class ProjectBudgetUpdate(BaseModel):
    total_budget_usd: float | None = Field(default=None, ge=0)
    monthly_budget_usd: float | None = Field(default=None, ge=0)
    daily_budget_usd: float | None = Field(default=None, ge=0)
    alert_threshold_pct: float | None = Field(default=None, ge=0, le=100)
    alert_webhook_url: str | None = None


class NotificationType(str, Enum):
    INFO = "info"
    SUCCESS = "success"
    WARNING = "warning"
    ERROR = "error"
    APPROVAL_REQUESTED = "approval_requested"
    APPROVAL_DECIDED = "approval_decided"
    SCOPE_EXPIRING = "scope_expiring"
    BUDGET_WARNING = "budget_warning"
    SYSTEM = "system"


class NotificationBase(BaseModel):
    type: NotificationType
    title: str = Field(min_length=1, max_length=200)
    message: str
    data: dict[str, Any] = Field(default_factory=dict)


class NotificationCreate(NotificationBase):
    user_id: UUID
    project_id: UUID | None = None


class NotificationUpdate(BaseModel):
    is_read: bool


class NotificationRead(NotificationBase):
    id: UUID
    user_id: UUID
    project_id: UUID | None
    is_read: bool
    read_at: datetime | None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class PaginatedNotifications(BaseModel):
    items: list[NotificationRead]
    total: int
    page: int
    page_size: int
    total_pages: int


# MFA/TOTP Schemas
class MFASetupResponse(BaseModel):
    """Response when initiating MFA setup - includes QR code data."""
    secret: str
    qr_code_uri: str
    backup_codes: list[str]


class MFAVerifyRequest(BaseModel):
    """Request to verify a TOTP code."""
    code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class MFAEnableRequest(BaseModel):
    """Request to enable MFA after verification."""
    code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")
    backup_codes: list[str] = Field(default_factory=list)


class MFADisableRequest(BaseModel):
    """Request to disable MFA."""
    password: str = Field(min_length=8, max_length=128)
    code: str | None = Field(default=None, min_length=6, max_length=6, pattern=r"^\d{6}$")


class MFAStatusResponse(BaseModel):
    """Current MFA status for the user."""
    enabled: bool
    backup_codes_remaining: int


# Session Schemas
class SessionRead(BaseModel):
    id: UUID
    user_id: UUID
    created_at: datetime
    expires_at: datetime
    last_seen_at: datetime
    ip: str | None
    user_agent: str | None
    mfa_verified: bool
    current: bool = False

    class Config:
        from_attributes = True


class SessionRevokeRequest(BaseModel):
    session_id: UUID


class SessionRevokeAllRequest(BaseModel):
    exclude_current: bool = True


# Asset Schemas
class AssetBase(BaseModel):
    kind: str = Field(min_length=1, max_length=50, pattern=r"^[a-z_]+$")
    name: str = Field(min_length=1, max_length=200)
    locator: str = Field(min_length=1)
    asset_metadata: dict[str, Any] = Field(default_factory=dict)


class AssetCreate(AssetBase):
    pass


class AssetUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    locator: str | None = Field(default=None, min_length=1)
    asset_metadata: dict[str, Any] | None = None
    status: str | None = Field(default=None, pattern=r"^(registered|verified|archived|quarantined)$")


class AssetRead(AssetBase):
    id: UUID
    project_id: UUID
    content_sha256: str | None = None
    storage_key: str | None = None
    status: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# Scope-Asset Association Schemas
class ScopeAssetBase(BaseModel):
    asset_id: UUID
    inclusion: str = Field(default="authorized", pattern=r"^(authorized|unauthorized|excluded)$")


class ScopeAssetCreate(ScopeAssetBase):
    pass


class ScopeAssetUpdate(BaseModel):
    inclusion: str | None = Field(default=None, pattern=r"^(authorized|unauthorized|excluded)$")


class ScopeAssetRead(ScopeAssetBase):
    scope_id: UUID
    created_at: datetime

    class Config:
        from_attributes = True


class AssetWithScopeAssets(AssetRead):
    scope_assets: list[ScopeAssetRead] = Field(default_factory=list)