"""Add MFA columns to users table."""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "mfa_users_001"
down_revision: Union[str, None] = "add_task_runs_run_metadata"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add MFA and account status columns to users (idempotent)
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    cols = [c["name"] for c in inspector.get_columns("users")]
    
    if "mfa_totp_secret_enc" not in cols:
        op.add_column("users", sa.Column("mfa_totp_secret_enc", postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    if "locale" not in cols:
        op.add_column("users", sa.Column("locale", sa.String(length=10), nullable=False, server_default="en"))
    if "status" not in cols:
        op.add_column("users", sa.Column("status", sa.String(length=20), nullable=False, server_default="active"))
    if "failed_logins" not in cols:
        op.add_column("users", sa.Column("failed_logins", sa.Integer(), nullable=False, server_default="0"))
    if "locked_until" not in cols:
        op.add_column("users", sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    for col in ["locked_until", "failed_logins", "status", "locale", "mfa_totp_secret_enc"]:
        op.drop_column("users", col)