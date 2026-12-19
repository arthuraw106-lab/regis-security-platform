"""Change embedding vector dimension to 384 for local models.

Revision ID: change_embedding_vector_dimension
Revises: make_created_by_id_nullable
Create Date: 2026-12-13 12:25:00.000000

"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector as PG_VECTOR

# revision identifiers, used by Alembic.
revision = "chg_emb_vec_dim"
down_revision = "make_created_by_id_nullable"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Drop HNSW index first (it depends on the vector column)
    op.execute("DROP INDEX IF EXISTS ix_embeddings_vector_hnsw;")
    
    # Alter the vector column to use 384 dimensions
    op.alter_column(
        "embeddings",
        "vector",
        existing_type=PG_VECTOR(),
        type_=PG_VECTOR(384),
        existing_nullable=False,
    )


def downgrade() -> None:
    # Drop HNSW index first
    op.execute("DROP INDEX IF EXISTS ix_embeddings_vector_hnsw;")
    
    # Revert to default dimension (1536)
    op.alter_column(
        "embeddings",
        "vector",
        existing_type=PG_VECTOR(384),
        type_=PG_VECTOR(),
        existing_nullable=False,
    )