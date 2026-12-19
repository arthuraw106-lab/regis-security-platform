"""Alter concept_relationships.created_by_kind column to use new enum type."""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'alter_enum_type'
down_revision: Union[str, None] = 'add_enum_type'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Alter concept_relationships.created_by_kind column
    op.alter_column(
        'concept_relationships',
        'created_by_kind',
        existing_type=postgresql.ENUM('user', 'import', 'agent', name='concept_version_created_by'),
        type_=sa.Enum('user', 'import', 'agent', name='concept_version_created_by_kind'),
        existing_nullable=False,
        postgresql_using='created_by_kind::text::concept_version_created_by_kind',
    )
    
    # Alter concept_versions.created_by_kind column
    op.alter_column(
        'concept_versions',
        'created_by_kind',
        existing_type=postgresql.ENUM('user', 'import', 'agent', name='concept_version_created_by'),
        type_=sa.Enum('user', 'import', 'agent', name='concept_version_created_by_kind'),
        existing_nullable=False,
        postgresql_using='created_by_kind::text::concept_version_created_by_kind',
    )
    
    # Alter review_tasks.opened_by_kind column
    op.alter_column(
        'review_tasks',
        'opened_by_kind',
        existing_type=postgresql.ENUM('user', 'import', 'agent', name='concept_version_created_by'),
        type_=sa.Enum('user', 'import', 'agent', name='concept_version_created_by_kind'),
        existing_nullable=False,
        postgresql_using='opened_by_kind::text::concept_version_created_by_kind',
    )


def downgrade() -> None:
    op.alter_column(
        'concept_relationships',
        'created_by_kind',
        existing_type=sa.Enum('user', 'import', 'agent', name='concept_version_created_by_kind'),
        type_=postgresql.ENUM('user', 'import', 'agent', name='concept_version_created_by'),
        existing_nullable=False,
        postgresql_using='created_by_kind::text::concept_version_created_by',
    )
    op.alter_column(
        'concept_versions',
        'created_by_kind',
        existing_type=sa.Enum('user', 'import', 'agent', name='concept_version_created_by_kind'),
        type_=postgresql.ENUM('user', 'import', 'agent', name='concept_version_created_by'),
        existing_nullable=False,
        postgresql_using='created_by_kind::text::concept_version_created_by',
    )
    op.alter_column(
        'review_tasks',
        'opened_by_kind',
        existing_type=sa.Enum('user', 'import', 'agent', name='concept_version_created_by_kind'),
        type_=postgresql.ENUM('user', 'import', 'agent', name='concept_version_created_by'),
        existing_nullable=False,
        postgresql_using='opened_by_kind::text::concept_version_created_by',
    )