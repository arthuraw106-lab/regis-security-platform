"""P0: Assets and ScopeAssets tables

Revision ID: p0_assets_scope
Revises: 7f1e62340f7b
Create Date: 2026-12-08
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "p0_assets_scope"
down_revision: Union[str, None] = "7f1e62340f7b"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # asset table
    op.create_table('assets',
        sa.Column('id', sa.UUID(as_uuid=False), nullable=False),
        sa.Column('project_id', sa.UUID(as_uuid=False), nullable=False),
        sa.Column('kind', sa.String(length=50), nullable=False),
        sa.Column('name', sa.String(length=200), nullable=False),
        sa.Column('locator', sa.Text(), nullable=False),
        sa.Column('metadata', postgresql.JSONB(astext_type=sa.Text()), server_default='{}', nullable=False),
        sa.Column('content_sha256', sa.LargeBinary(length=32), nullable=True),
        sa.Column('storage_key', sa.Text(), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=False, server_default='registered'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_assets_project_id'), 'assets', ['project_id'], unique=False)
    op.create_index(op.f('ix_assets_kind'), 'assets', ['kind'], unique=False)
    op.create_index(op.f('ix_assets_project_kind'), 'assets', ['project_id', 'kind'], unique=False)
    op.create_index(op.f('ix_assets_status'), 'assets', ['status'], unique=False)
    
    # scope_asset table (for scope inclusion/exclusion)
    op.create_table('scope_assets',
        sa.Column('scope_id', sa.UUID(as_uuid=False), nullable=False),
        sa.Column('asset_id', sa.UUID(as_uuid=False), nullable=False),
        sa.Column('inclusion', sa.String(length=20), nullable=False, server_default='authorized'),
        sa.ForeignKeyConstraint(['asset_id'], ['assets.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['scope_id'], ['project_scopes.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('scope_id', 'asset_id')
    )
    op.create_index(op.f('ix_scope_assets_asset_id'), 'scope_assets', ['asset_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_scope_assets_asset_id'), table_name='scope_assets')
    op.drop_table('scope_assets')
    
    op.drop_index(op.f('ix_assets_status'), table_name='assets')
    op.drop_index(op.f('ix_assets_project_kind'), table_name='assets')
    op.drop_index(op.f('ix_assets_kind'), table_name='assets')
    op.drop_index(op.f('ix_assets_project_id'), table_name='assets')
    op.drop_table('assets')
