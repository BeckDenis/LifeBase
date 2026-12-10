"""initial empty

Revision ID: af17a72e99d8
Revises:
Create Date: 2026-12-10 05:46:56.606993

"""

from collections.abc import Sequence

# revision identifiers, used by Alembic.
revision: str = "af17a72e99d8"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
