"""Rename assets.metadata to asset_metadata

Revision ID: rename_asset_md
Revises: p0_assets_scope
Create Date: 2026-12-08
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "rename_asset_md"
down_revision: Union[str, None] = "p0_assets_scope"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column('assets', 'metadata', new_column_name='asset_metadata')


def downgrade() -> None:
    op.alter_column('assets', 'asset_metadata', new_column_name='metadata')
