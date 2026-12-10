"""previous refresh token hash

Revision ID: 01493a083370
Revises: dc909f930cb5
Create Date: 2026-12-10 12:12:46.631717

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "01493a083370"
down_revision: str | Sequence[str] | None = "dc909f930cb5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table("auth_sessions", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("previous_refresh_token_hash", sa.String(length=64), nullable=True)
        )
        batch_op.create_index(
            batch_op.f("ix_auth_sessions_previous_refresh_token_hash"),
            ["previous_refresh_token_hash"],
            unique=False,
        )


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("auth_sessions", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_auth_sessions_previous_refresh_token_hash"))
        batch_op.drop_column("previous_refresh_token_hash")
