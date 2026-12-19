"""Make concept_versions.created_by_id nullable."""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'make_created_by_id_nullable'
down_revision: Union[str, None] = 'alter_enum_type'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column('concept_versions', 'created_by_id',
                    existing_type=sa.String(36),
                    nullable=True)


def downgrade() -> None:
    op.alter_column('concept_versions', 'created_by_id',
                    existing_type=sa.String(36),
                    nullable=False)