"""usernames

Revision ID: d6ff5099141f
Revises: 6769c6c08734
Create Date: 2026-12-10 22:35:10.060816

"""

import secrets
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d6ff5099141f"
down_revision: str | Sequence[str] | None = "6769c6c08734"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.add_column(sa.Column("username", sa.String(length=30), nullable=True))
        batch_op.add_column(
            sa.Column("username_changed_at", sa.DateTime(timezone=True), nullable=True)
        )

    # Existing users get a placeholder nickname; they can change it in the profile at once.
    users = sa.table("users", sa.column("id", sa.Uuid()), sa.column("username", sa.String()))
    connection = op.get_bind()
    for (user_id,) in connection.execute(sa.select(users.c.id)).all():
        connection.execute(
            users.update()
            .where(users.c.id == user_id)
            .values(username=f"user_{secrets.token_hex(6)}")
        )

    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.alter_column("username", existing_type=sa.String(length=30), nullable=False)
        batch_op.create_unique_constraint(batch_op.f("uq_users_username"), ["username"])


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f("uq_users_username"), type_="unique")
        batch_op.drop_column("username_changed_at")
        batch_op.drop_column("username")
