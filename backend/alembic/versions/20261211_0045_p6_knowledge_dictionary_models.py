"""P6: Add Knowledge/Dictionary/Embedding models (Part 2)

Revision ID: p6_knowledge_dictionary_models
Revises: 375846dffd1a
Create Date: 2026-12-11
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from pgvector.sqlalchemy import Vector as PG_VECTOR

# revision identifiers, used by Alembic.
revision: str = "p6_knowledge_dictionary_models"
down_revision: Union[str, None] = "375846dffd1a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _create_enum(name: str, *values: str) -> postgresql.ENUM:
    return postgresql.ENUM(*values, name=name, create_type=False)


def upgrade() -> None:
    # --- Create enum types ---
    knowledge_source_kind = _create_enum(
        "knowledge_source_kind",
        "cve", "cwe", "capec", "attack", "owasp", "nist", "cisa",
        "iso27001", "rfc", "vendor_advisory", "official_doc",
        "book_paper", "internal", "other"
    )
    knowledge_source_reliability = _create_enum(
        "knowledge_source_reliability",
        "authoritative", "reputable", "community", "unverified"
    )
    knowledge_source_status = _create_enum(
        "knowledge_source_status",
        "active", "superseded", "retired"
    )
    knowledge_scope = _create_enum(
        "knowledge_scope",
        "global_curated", "org_private"
    )
    concept_kind = _create_enum(
        "concept_kind",
        "term", "weakness", "vulnerability", "attack_pattern",
        "technique", "control", "standard", "tool", "protocol",
        "framework", "practice"
    )
    concept_status = _create_enum(
        "concept_status",
        "candidate", "in_review", "published", "deprecated", "rejected"
    )
    concept_origin = _create_enum(
        "concept_origin",
        "human", "import", "ai_draft"
    )
    term_kind = _create_enum(
        "term_kind",
        "preferred", "alternative", "abbreviation",
        "transliteration", "deprecated"
    )
    term_lang = _create_enum(
        "term_lang",
        "en", "fa"
    )
    concept_version_status = _create_enum(
        "concept_version_status",
        "draft", "submitted", "approved", "rejected", "superseded"
    )
    concept_version_created_by = _create_enum(
        "concept_version_created_by",
        "user", "import", "agent"
    )
    relationship_type = _create_enum(
        "relationship_type",
        "parent_of", "instance_of", "related_to", "mitigated_by",
        "exploits_weakness", "affects", "mapped_to", "detected_by",
        "requires", "supersedes", "translation_variant_of"
    )
    relationship_confidence = _create_enum(
        "relationship_confidence",
        "authoritative", "curated", "suggested"
    )
    relationship_status = _create_enum(
        "relationship_status",
        "suggested", "approved", "rejected"
    )
    reference_support = _create_enum(
        "reference_support",
        "definition", "explanation", "example", "standard_mapping", "other"
    )
    review_task_kind = _create_enum(
        "review_task_kind",
        "new_concept", "edit", "translation", "relationship",
        "duplicate_merge", "conflict", "outdated_check"
    )
    review_task_state = _create_enum(
        "review_task_state",
        "open", "claimed", "changes_requested", "approved", "rejected", "escalated"
    )
    knowledge_flag_kind = _create_enum(
        "knowledge_flag_kind",
        "possible_duplicate", "conflicting_definition", "outdated",
        "broken_reference", "license_issue"
    )
    knowledge_flag_state = _create_enum(
        "knowledge_flag_state",
        "open", "resolved", "dismissed"
    )
    embedding_owner_kind = _create_enum(
        "embedding_owner_kind",
        "concept_version", "finding", "memory_record", "document_chunk", "evidence"
    )
    embedding_status = _create_enum(
        "embedding_status",
        "current", "stale", "deleted"
    )

    # Create enum types if they don't exist
    bind = op.get_bind()
    for enum_type in [
        knowledge_source_kind, knowledge_source_reliability, knowledge_source_status,
        knowledge_scope, concept_kind, concept_status, concept_origin,
        term_kind, term_lang, concept_version_status, concept_version_created_by,
        relationship_type, relationship_confidence, relationship_status,
        reference_support, review_task_kind, review_task_state,
        knowledge_flag_kind, knowledge_flag_state,
        embedding_owner_kind, embedding_status,
    ]:
        try:
            enum_type.create(bind, checkfirst=True)
        except Exception:
            pass  # Type already exists

    # --- knowledge_sources table ---
    op.create_table(
        "knowledge_sources",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("kind", knowledge_source_kind, nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("publisher", sa.String(length=300), nullable=True),
        sa.Column("url", sa.String(length=1000), nullable=True),
        sa.Column("identifier", sa.String(length=100), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("content_sha256", postgresql.BYTEA(), nullable=True),
        sa.Column("snapshot_ref", sa.String(length=500), nullable=True),
        sa.Column("license", sa.String(length=100), nullable=True),
        sa.Column("redistribution_allowed", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("reliability", knowledge_source_reliability, nullable=False, server_default="unverified"),
        sa.Column("status", knowledge_source_status, nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("org_id", "kind", "identifier", name="uq_knowledge_source_org_kind_identifier"),
    )
    op.create_index("ix_knowledge_sources_org_kind", "knowledge_sources", ["org_id", "kind"])
    op.create_index("ix_knowledge_sources_verified", "knowledge_sources", ["org_id", "last_verified_at"])
    op.create_index("ix_knowledge_sources_org_status", "knowledge_sources", ["org_id", "status"])

    # --- knowledge_concepts table ---
    op.create_table(
        "knowledge_concepts",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("scope", knowledge_scope, nullable=False, server_default="org_private"),
        sa.Column("slug", sa.String(length=200), nullable=False),
        sa.Column("category", sa.String(length=100), nullable=True),
        sa.Column("concept_kind", concept_kind, nullable=False, server_default="term"),
        sa.Column("external_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("current_version_id", postgresql.UUID(as_uuid=False), nullable=True),
        sa.Column("status", concept_status, nullable=False, server_default="candidate"),
        sa.Column("origin", concept_origin, nullable=False, server_default="human"),
        sa.Column("canonical_key", sa.String(length=300), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("org_id", "slug", name="uq_knowledge_concept_org_slug"),
    )
    # Partial unique index for canonical_key (only for published/in_review)
    op.create_index(
        "uq_knowledge_concept_canonical_published",
        "knowledge_concepts",
        ["org_id", "canonical_key"],
        unique=True,
        postgresql_where=sa.text("status IN ('published','in_review')")
    )
    op.create_index("ix_knowledge_concepts_org_scope_status", "knowledge_concepts", ["org_id", "scope", "status"])
    op.create_index("ix_knowledge_concepts_category", "knowledge_concepts", ["org_id", "category"])

    # --- concept_terms table ---
    op.create_table(
        "concept_terms",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("concept_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("lang", term_lang, nullable=False),
        sa.Column("text", sa.String(length=500), nullable=False),
        sa.Column("text_normalized", sa.String(length=500), nullable=False),
        sa.Column("kind", term_kind, nullable=False, server_default="alternative"),
        sa.Column("usage_note", sa.Text(), nullable=True),
        sa.Column("source_id", postgresql.UUID(as_uuid=False), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["concept_id"], ["knowledge_concepts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_id"], ["knowledge_sources.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("concept_id", "lang", "text_normalized", name="uq_concept_term"),
    )
    # Partial unique index for preferred term per lang
    op.create_index(
        "uq_concept_term_preferred_per_lang",
        "concept_terms",
        ["concept_id", "lang"],
        unique=True,
        postgresql_where=sa.text("kind = 'preferred'")
    )
    op.create_index("ix_concept_terms_lang_normalized", "concept_terms", ["lang", "text_normalized"])
    op.create_index("ix_concept_terms_concept_id", "concept_terms", ["concept_id"])
    # GIN trigram index for fuzzy search (created via migration SQL)
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm;")
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_concept_terms_text_normalized_trgm "
        "ON concept_terms USING GIN (text_normalized gin_trgm_ops);"
    )

    # --- concept_versions table ---
    op.create_table(
        "concept_versions",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("concept_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("version_no", sa.Integer(), nullable=False),
        sa.Column("original_definition", sa.Text(), nullable=True),
        sa.Column("original_definition_source_id", postgresql.UUID(as_uuid=False), nullable=True),
        sa.Column("explanation_en", sa.Text(), nullable=True),
        sa.Column("explanation_fa", sa.Text(), nullable=True),
        sa.Column("technical_explanation", sa.Text(), nullable=True),
        sa.Column("practical_context", sa.Text(), nullable=True),
        sa.Column("examples", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("change_summary", sa.Text(), nullable=True),
        sa.Column("created_by_kind", concept_version_created_by, nullable=False),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("status", concept_version_status, nullable=False, server_default="draft"),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("content_hash", postgresql.BYTEA(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["concept_id"], ["knowledge_concepts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["original_definition_source_id"], ["knowledge_sources.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("concept_id", "version_no", name="uq_concept_version"),
    )
    op.create_index("ix_concept_versions_concept_status", "concept_versions", ["concept_id", "status"])
    # Add FK from knowledge_concepts.current_version_id to concept_versions.id (circular dependency resolution)
    op.create_foreign_key(
        "fk_knowledge_concepts_current_version_id",
        "knowledge_concepts",
        "concept_versions",
        ["current_version_id"],
        ["id"],
        ondelete="SET NULL",
    )

    # --- concept_relationships table ---
    op.create_table(
        "concept_relationships",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("from_concept_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("to_concept_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("rel_type", relationship_type, nullable=False),
        sa.Column("directed", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("source_id", postgresql.UUID(as_uuid=False), nullable=True),
        sa.Column("confidence", relationship_confidence, nullable=False, server_default="suggested"),
        sa.Column("status", relationship_status, nullable=False, server_default="suggested"),
        sa.Column("created_by_kind", concept_version_created_by, nullable=False),
        sa.Column("reviewed_by", postgresql.UUID(as_uuid=False), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["from_concept_id"], ["knowledge_concepts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["to_concept_id"], ["knowledge_concepts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_id"], ["knowledge_sources.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reviewed_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("from_concept_id", "to_concept_id", "rel_type", name="uq_concept_relationship"),
        sa.CheckConstraint("from_concept_id <> to_concept_id", name="ck_concept_relationship_no_self"),
    )
    op.create_index("ix_concept_relationships_to_status", "concept_relationships", ["to_concept_id", "status"])
    op.create_index("ix_concept_relationships_type_status", "concept_relationships", ["rel_type", "status"])
    op.create_index("ix_concept_relationships_from_concept", "concept_relationships", ["from_concept_id"])

    # --- concept_references table ---
    op.create_table(
        "concept_references",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("concept_version_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("locator", sa.String(length=500), nullable=True),
        sa.Column("support", reference_support, nullable=False),
        sa.Column("quote_hash", postgresql.BYTEA(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["concept_version_id"], ["concept_versions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_id"], ["knowledge_sources.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("concept_version_id", "source_id", "locator", name="uq_concept_reference"),
    )

    # --- concept_tags table ---
    op.create_table(
        "concept_tags",
        sa.Column("concept_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("tag", sa.String(length=100), nullable=False),
        sa.ForeignKeyConstraint(["concept_id"], ["knowledge_concepts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("concept_id", "tag"),
    )

    # --- review_tasks table ---
    op.create_table(
        "review_tasks",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("concept_version_id", postgresql.UUID(as_uuid=False), nullable=True),
        sa.Column("relationship_id", postgresql.UUID(as_uuid=False), nullable=True),
        sa.Column("kind", review_task_kind, nullable=False),
        sa.Column("state", review_task_state, nullable=False, server_default="open"),
        sa.Column("assigned_to", postgresql.UUID(as_uuid=False), nullable=True),
        sa.Column("required_roles", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="[]"),
        sa.Column("opened_by_kind", concept_version_created_by, nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decision_note", sa.Text(), nullable=True),
        sa.Column("decided_by", postgresql.UUID(as_uuid=False), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["concept_version_id"], ["concept_versions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["relationship_id"], ["concept_relationships.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["assigned_to"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["decided_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_review_tasks_state_kind", "review_tasks", ["state", "kind"])
    op.create_index("ix_review_tasks_assigned", "review_tasks", ["assigned_to", "state"])
    op.create_index("ix_review_tasks_due", "review_tasks", ["due_at"])

    # --- knowledge_flags table ---
    op.create_table(
        "knowledge_flags",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("concept_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("kind", knowledge_flag_kind, nullable=False),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("state", knowledge_flag_state, nullable=False, server_default="open"),
        sa.Column("detected_by", sa.String(length=100), nullable=False),
        sa.Column("detected_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["concept_id"], ["knowledge_concepts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_knowledge_flags_concept_state", "knowledge_flags", ["concept_id", "state"])
    op.create_index("ix_knowledge_flags_kind_state", "knowledge_flags", ["kind", "state"])

    # --- embeddings table ---
    # pgvector extension must be available
    op.execute("CREATE EXTENSION IF NOT EXISTS vector;")

    op.create_table(
        "embeddings",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=False), nullable=True),
        sa.Column("owner_kind", embedding_owner_kind, nullable=False),
        sa.Column("owner_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("chunk_no", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("content_hash", postgresql.BYTEA(), nullable=False),
        sa.Column("embedding_model", sa.String(length=200), nullable=False),
        sa.Column("dimension", sa.Integer(), nullable=False),
        sa.Column("vector", PG_VECTOR(), nullable=False),
        sa.Column("lang", sa.String(length=10), nullable=True),
        sa.Column("status", embedding_status, nullable=False, server_default="current"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("owner_kind", "owner_id", "chunk_no", "embedding_model", name="uq_embedding"),
    )
    op.create_index("ix_embeddings_org_project_kind", "embeddings", ["org_id", "project_id", "owner_kind"])
    op.create_index("ix_embeddings_owner", "embeddings", ["owner_kind", "owner_id"])
    op.create_index("ix_embeddings_status", "embeddings", ["status"])
    # ANN index (HNSW) for vector similarity search - created after data is loaded with known dimension
    # op.execute(
    #     "CREATE INDEX IF NOT EXISTS ix_embeddings_vector_hnsw "
    #     "ON embeddings USING hnsw (vector vector_cosine_ops) "
    #     "WITH (m = 16, ef_construction = 64);"
    # )


def downgrade() -> None:
    # Drop FK from knowledge_concepts.current_version_id to concept_versions.id (circular dependency resolution)
    op.drop_constraint("fk_knowledge_concepts_current_version_id", "knowledge_concepts", type_="foreignkey")

    # Drop tables in reverse order
    op.drop_table("embeddings")
    op.drop_table("knowledge_flags")
    op.drop_table("review_tasks")
    op.drop_table("concept_tags")
    op.drop_table("concept_references")
    op.drop_table("concept_relationships")
    op.drop_table("concept_versions")
    op.drop_table("concept_terms")
    op.drop_table("knowledge_concepts")
    op.drop_table("knowledge_sources")

    # Drop enum types
    bind = op.get_bind()
    enum_names = [
        "embedding_status", "embedding_owner_kind",
        "knowledge_flag_state", "knowledge_flag_kind",
        "review_task_state", "review_task_kind",
        "reference_support",
        "relationship_status", "relationship_confidence", "relationship_type",
        "concept_version_created_by", "concept_version_status",
        "term_lang", "term_kind",
        "concept_origin", "concept_status", "concept_kind", "knowledge_scope",
        "knowledge_source_status", "knowledge_source_reliability", "knowledge_source_kind",
    ]
    for enum_name in enum_names:
        try:
            sa.Enum(name=enum_name).drop(bind, checkfirst=True)
        except Exception:
            pass