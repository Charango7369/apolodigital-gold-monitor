"""Agrega token_valid_after y token_version a users para invalidación inmediata de JWT.

Revision ID: 0006_user_token_revocation
Revises: 0005_platform_superadmin_rls
Create Date: 2026-12-06 11:45:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0006_user_token_revocation"
down_revision: str | Sequence[str] | None = "0005_platform_superadmin_rls"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("token_valid_after", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column("token_version", sa.Integer(), nullable=False, server_default=sa.text("0")),
    )


def downgrade() -> None:
    op.drop_column("users", "token_version")
    op.drop_column("users", "token_valid_after")
