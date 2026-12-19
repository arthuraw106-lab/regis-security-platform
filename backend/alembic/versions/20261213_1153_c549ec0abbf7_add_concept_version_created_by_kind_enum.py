"""Add concept_version_created_by_kind enum type."""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'add_enum_type'
down_revision: Union[str, None] = 'p6_knowledge_dictionary_models'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create the enum type
    enum = sa.Enum('user', 'import', 'agent', name='concept_version_created_by_kind')
    enum.create(op.get_bind(), checkfirst=True)


def downgrade() -> None:
    enum = sa.Enum('user', 'import', 'agent', name='concept_version_created_by_kind')
    enum.drop(op.get_bind(), checkfirst=True)