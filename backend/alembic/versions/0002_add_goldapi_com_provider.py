"""Agrega proveedor Gold-API.com (Opción B) al catálogo global.

Revision ID: 0002_add_goldapi_com_provider
Revises: 0001_initial_schema_and_rls
Create Date: 2026-12-04 12:25:00
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0002_add_goldapi_com_provider"
down_revision: str | Sequence[str] | None = "0001_initial_schema_and_rls"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        INSERT INTO providers (id, code, name, base_url, is_active, monthly_quota_limit)
        VALUES (
            '10000000-0000-0000-0000-000000000003',
            'goldapi_com',
            'Gold-API.com',
            'https://api.gold-api.com',
            true,
            NULL
        )
        ON CONFLICT (code) DO NOTHING;
        """
    )
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'goldmonitor_app') THEN
                GRANT UPDATE ON official_exchange_rates TO goldmonitor_app;
            END IF;
        END
        $$;
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'goldmonitor_app') THEN
                REVOKE UPDATE ON official_exchange_rates FROM goldmonitor_app;
            END IF;
        END
        $$;
        """
    )
    op.execute("DELETE FROM providers WHERE code = 'goldapi_com';")
