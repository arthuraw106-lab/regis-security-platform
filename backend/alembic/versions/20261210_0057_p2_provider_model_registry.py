"""P2: Add ModelProvider, Model, ProviderCredentialEnvelope, UsageRecord models

Revision ID: p2_provider_model_registry
Revises: rename_asset_md
Create Date: 2026-12-10
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "p2_provider_model_registry"
down_revision: Union[str, None] = "rename_asset_md"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create enums (checkfirst=True to handle existing)
    providerkind = postgresql.ENUM(
        "openai_compatible",
        "anthropic",
        "gemini",
        "azure_openai",
        "bedrock",
        "vertex_ai",
        "huggingface",
        "ollama",
        "local",
        "custom",
        name="providerkind",
        create_type=False,  # Don't auto-create, we'll handle it manually
    )

    providerstatus = postgresql.ENUM(
        "unknown",
        "healthy",
        "degraded",
        "unhealthy",
        "disabled",
        name="providerstatus",
        create_type=False,
    )

    modelcapability = postgresql.ENUM(
        "chat",
        "completion",
        "embedding",
        "image_generation",
        "image_analysis",
        "audio_transcription",
        "audio_generation",
        "moderation",
        "function_calling",
        "structured_output",
        "vision",
        "reasoning",
        name="modelcapability",
        create_type=False,
    )

    modelstatus = postgresql.ENUM(
        "active",
        "deprecated",
        "retired",
        "testing",
        name="modelstatus",
        create_type=False,
    )

    credentialencryptionalgorithm = postgresql.ENUM(
        "aes256_gcm",
        "chacha20_poly1305",
        name="credentialencryptionalgorithm",
        create_type=False,
    )

    # Create enum types if they don't exist
    bind = op.get_bind()
    for enum_type in [providerkind, providerstatus, modelcapability, modelstatus, credentialencryptionalgorithm]:
        try:
            enum_type.create(bind, checkfirst=True)
        except Exception:
            pass  # Type already exists

    # model_providers table
    op.create_table(
        "model_providers",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("provider_id", sa.String(length=100), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("kind", providerkind, nullable=False),
        sa.Column("base_url", sa.String(length=500), nullable=True),
        sa.Column("default_headers", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("health_check_path", sa.String(length=200), nullable=True),
        sa.Column("health_check_interval_sec", sa.Integer(), nullable=False, server_default="60"),
        sa.Column("rate_limit_requests_per_min", sa.Integer(), nullable=True),
        sa.Column("rate_limit_tokens_per_min", sa.Integer(), nullable=True),
        sa.Column("fallback_provider_id", sa.String(length=100), nullable=True),
        sa.Column("circuit_breaker_threshold", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("circuit_breaker_timeout_sec", sa.Integer(), nullable=False, server_default="60"),
        sa.Column("status", providerstatus, nullable=False, server_default="unknown"),
        sa.Column("last_health_check_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_health_check_result", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("provider_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project_id", "provider_id", name="uq_model_provider"),
    )
    op.create_index("ix_model_providers_kind", "model_providers", ["kind"])
    op.create_index("ix_model_providers_project_id", "model_providers", ["project_id"])
    op.create_index("ix_model_providers_project_kind", "model_providers", ["project_id", "kind"])
    op.create_index("ix_model_providers_provider_id", "model_providers", ["provider_id"])
    op.create_index("ix_model_providers_status", "model_providers", ["project_id", "status"])

    # models table
    op.create_table(
        "models",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("provider_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("model_id", sa.String(length=200), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("capabilities", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="[]"),
        sa.Column("context_window", sa.Integer(), nullable=False, server_default="4096"),
        sa.Column("max_output_tokens", sa.Integer(), nullable=True),
        sa.Column("input_price_per_1m_usd", sa.Numeric(precision=18, scale=8), nullable=False, server_default="0"),
        sa.Column("output_price_per_1m_usd", sa.Numeric(precision=18, scale=8), nullable=False, server_default="0"),
        sa.Column("embedding_dimensions", sa.Integer(), nullable=True),
        sa.Column("default_parameters", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("supported_parameters", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("status", modelstatus, nullable=False, server_default="active"),
        sa.Column("deprecated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deprecated_reason", sa.Text(), nullable=True),
        sa.Column("model_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["provider_id"], ["model_providers.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("provider_id", "model_id", name="uq_model_provider_model"),
    )
    op.create_index("ix_models_model_id", "models", ["model_id"])
    op.create_index("ix_models_project_id", "models", ["project_id"])
    op.create_index("ix_models_provider_id", "models", ["provider_id"])
    op.create_index("ix_models_project_capabilities", "models", ["project_id"])
    op.create_index("ix_models_status", "models", ["project_id", "status"])

    # provider_credential_envelopes table
    op.create_table(
        "provider_credential_envelopes",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("provider_id", sa.String(length=100), nullable=True),
        sa.Column("label", sa.String(length=100), nullable=True),
        sa.Column("wrapped_dek", sa.LargeBinary(), nullable=False),
        sa.Column("kek_key_id", sa.String(length=100), nullable=False),
        sa.Column("algorithm", credentialencryptionalgorithm, nullable=False, server_default="aes256_gcm"),
        sa.Column("encrypted_payload", sa.LargeBinary(), nullable=False),
        sa.Column("aad", sa.LargeBinary(), nullable=True),
        sa.Column("nonce", sa.LargeBinary(), nullable=False),
        sa.Column("rotated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rotated_by", postgresql.UUID(as_uuid=False), nullable=True),
        sa.Column("previous_kek_key_id", sa.String(length=100), nullable=True),
        sa.Column("last_accessed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("access_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_by", postgresql.UUID(as_uuid=False), nullable=True),
        sa.Column("revoked_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project_id", "provider_id", "label", name="uq_provider_credential_envelope"),
    )
    op.create_index("ix_provider_credential_envelopes_project_id", "provider_credential_envelopes", ["project_id"])
    op.create_index("ix_provider_credential_envelopes_project_provider", "provider_credential_envelopes", ["project_id", "provider_id"])
    op.create_index("ix_provider_credential_envelopes_provider_id", "provider_credential_envelopes", ["provider_id"])
    op.create_index("ix_provider_credential_envelopes_kek", "provider_credential_envelopes", ["kek_key_id"])

    # usage_records table
    op.create_table(
        "usage_records",
        sa.Column("id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=False), nullable=False),
        sa.Column("task_run_id", postgresql.UUID(as_uuid=False), nullable=True),
        sa.Column("attempt_id", postgresql.UUID(as_uuid=False), nullable=True),
        sa.Column("provider_id", sa.String(length=100), nullable=False),
        sa.Column("model_id", sa.String(length=200), nullable=False),
        sa.Column("request_type", sa.String(length=50), nullable=False),
        sa.Column("prompt_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completion_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("prompt_cost_usd", sa.Numeric(precision=18, scale=8), nullable=False, server_default="0"),
        sa.Column("completion_cost_usd", sa.Numeric(precision=18, scale=8), nullable=False, server_default="0"),
        sa.Column("total_cost_usd", sa.Numeric(precision=18, scale=8), nullable=False, server_default="0"),
        sa.Column("input_price_per_1m_usd", sa.Numeric(precision=18, scale=8), nullable=False, server_default="0"),
        sa.Column("output_price_per_1m_usd", sa.Numeric(precision=18, scale=8), nullable=False, server_default="0"),
        sa.Column("latency_ms", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="success"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("refusal_reason", sa.String(length=100), nullable=True),
        sa.Column("refusal_details", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("request_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("response_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("idempotency_key", sa.String(length=100), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["task_run_id"], ["task_runs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["attempt_id"], ["attempts.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_usage_records_project_occurred", "usage_records", ["project_id", "occurred_at"])
    op.create_index("ix_usage_records_task_run", "usage_records", ["task_run_id"])
    op.create_index("ix_usage_records_attempt", "usage_records", ["attempt_id"])
    op.create_index("ix_usage_records_provider_model", "usage_records", ["provider_id", "model_id"])
    op.create_index("ix_usage_records_idempotency", "usage_records", ["idempotency_key"])
    op.create_index("ix_usage_records_model_id", "usage_records", ["model_id"])
    op.create_index("ix_usage_records_occurred_at", "usage_records", ["occurred_at"])
    op.create_index("ix_usage_records_project_id", "usage_records", ["project_id"])
    op.create_index("ix_usage_records_provider_id", "usage_records", ["provider_id"])
    op.create_index("ix_usage_records_request_type", "usage_records", ["request_type"])
    op.create_index("ix_usage_records_status", "usage_records", ["status"])
    op.create_index("ix_usage_records_total_cost_usd", "usage_records", ["total_cost_usd"])
    op.create_index("ix_usage_records_total_tokens", "usage_records", ["total_tokens"])


def downgrade() -> None:
    # Drop tables
    op.drop_table("usage_records")
    op.drop_table("provider_credential_envelopes")
    op.drop_table("models")
    op.drop_table("model_providers")

    # Drop enums (only if no other tables use them)
    bind = op.get_bind()
    for enum_name in [
        "credentialencryptionalgorithm",
        "modelstatus",
        "modelcapability",
        "providerstatus",
        "providerkind",
    ]:
        try:
            enum_type = postgresql.ENUM(name=enum_name)
            enum_type.drop(bind, checkfirst=True)
        except Exception:
            pass  # Type doesn't exist or still in use