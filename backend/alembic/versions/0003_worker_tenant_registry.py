"""Registro global mínimo de tenants activos para evaluación del worker sin debilitar RLS.

Revision ID: 0003_worker_tenant_registry
Revises: 0002_add_goldapi_com_provider
Create Date: 2026-12-04 12:50:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0003_worker_tenant_registry"
down_revision: str | Sequence[str] | None = "0002_add_goldapi_com_provider"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "active_tenant_registry",
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.PrimaryKeyConstraint("tenant_id", name=op.f("pk_active_tenant_registry")),
    )

    # Poblar con tenants existentes si los hubiera
    op.execute(
        """
        CREATE OR REPLACE FUNCTION sync_active_tenant_registry()
        RETURNS TRIGGER
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = public, pg_catalog
        AS $$
        BEGIN
            IF TG_OP = 'DELETE' THEN
                DELETE FROM active_tenant_registry WHERE tenant_id = OLD.id;
                RETURN OLD;
            END IF;
            INSERT INTO active_tenant_registry (tenant_id, is_active)
            VALUES (NEW.id, NEW.is_active)
            ON CONFLICT (tenant_id) DO UPDATE SET is_active = EXCLUDED.is_active;
            RETURN NEW;
        END;
        $$;

        CREATE TRIGGER trg_sync_active_tenant_registry
        AFTER INSERT OR UPDATE OF is_active OR DELETE ON tenants
        FOR EACH ROW
        EXECUTE FUNCTION sync_active_tenant_registry();
        """
    )

    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'goldmonitor_app') THEN
                GRANT SELECT ON active_tenant_registry TO goldmonitor_app;
            END IF;
        END
        $$;
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_sync_active_tenant_registry ON tenants;")
    op.execute("DROP FUNCTION IF EXISTS sync_active_tenant_registry();")
    op.drop_table("active_tenant_registry")
