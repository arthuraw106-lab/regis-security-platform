"""Add missing columns to projects table."""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "projects_org_id_001"
down_revision: Union[str, None] = "mfa_users_001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add org_id to projects (idempotent)
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    cols = [c["name"] for c in inspector.get_columns("projects")]
    
    if "org_id" not in cols:
        op.add_column("projects", sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True))


def downgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    cols = [c["name"] for c in inspector.get_columns("projects")]
    if "org_id" in cols:
        op.drop_column("projects", "org_id")