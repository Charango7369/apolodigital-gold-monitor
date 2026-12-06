"""Soporte SuperAdmin de plataforma: soft-delete, must_change_password y políticas RLS seguras.

Revision ID: 0005_platform_superadmin_rls
Revises: 0004_saas_security_and_plans
Create Date: 2026-12-06 07:35:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0005_platform_superadmin_rls"
down_revision: str | Sequence[str] | None = "0004_saas_security_and_plans"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ADMIN_EXPR = "current_setting('app.is_platform_admin', true) = 'true'"


def upgrade() -> None:
    op.add_column("tenants", sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "users",
        sa.Column(
            "must_change_password",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )

    # Actualizar políticas RLS para habilitar acceso transaccional del SuperAdmin sin BYPASSRLS
    tid_expr = "tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid"
    tenants_tid = "id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid"
    tenants_uid = (
        "EXISTS (SELECT 1 FROM tenant_users tu WHERE tu.tenant_id = tenants.id "
        "AND tu.user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid "
        "AND tu.is_active = true)"
    )
    tu_uid = "user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid"

    op.execute(
        f"""
        DROP POLICY IF EXISTS tenants_select_policy ON tenants;
        CREATE POLICY tenants_select_policy ON tenants
          FOR SELECT USING (({tenants_tid}) OR ({tenants_uid}) OR ({_ADMIN_EXPR}));

        DROP POLICY IF EXISTS tenants_insert_policy ON tenants;
        CREATE POLICY tenants_insert_policy ON tenants
          FOR INSERT WITH CHECK (({tenants_tid}) OR ({_ADMIN_EXPR}));

        DROP POLICY IF EXISTS tenants_update_policy ON tenants;
        CREATE POLICY tenants_update_policy ON tenants
          FOR UPDATE USING (({tenants_tid}) OR ({_ADMIN_EXPR}))
          WITH CHECK (({tenants_tid}) OR ({_ADMIN_EXPR}));

        DROP POLICY IF EXISTS tenant_users_select_policy ON tenant_users;
        CREATE POLICY tenant_users_select_policy ON tenant_users
          FOR SELECT USING (({tid_expr}) OR ({tu_uid}) OR ({_ADMIN_EXPR}));

        DROP POLICY IF EXISTS tenant_users_insert_policy ON tenant_users;
        CREATE POLICY tenant_users_insert_policy ON tenant_users
          FOR INSERT WITH CHECK (({tid_expr}) OR ({_ADMIN_EXPR}));

        DROP POLICY IF EXISTS tenant_users_update_policy ON tenant_users;
        CREATE POLICY tenant_users_update_policy ON tenant_users
          FOR UPDATE USING (({tid_expr}) OR ({_ADMIN_EXPR}))
          WITH CHECK (({tid_expr}) OR ({_ADMIN_EXPR}));

        DROP POLICY IF EXISTS tenant_isolation_subscriptions ON tenant_subscriptions;
        CREATE POLICY tenant_isolation_subscriptions ON tenant_subscriptions
          USING (({tid_expr}) OR ({_ADMIN_EXPR}))
          WITH CHECK (({tid_expr}) OR ({_ADMIN_EXPR}));
        """
    )

    for tbl in ("tenant_pricing_settings", "tenant_alert_rules", "tenant_simulations"):
        op.execute(
            f"""
            DROP POLICY IF EXISTS {tbl}_select_policy ON {tbl};
            CREATE POLICY {tbl}_select_policy ON {tbl}
              FOR SELECT USING (({tid_expr}) OR ({_ADMIN_EXPR}));

            DROP POLICY IF EXISTS {tbl}_insert_policy ON {tbl};
            CREATE POLICY {tbl}_insert_policy ON {tbl}
              FOR INSERT WITH CHECK (({tid_expr}) OR ({_ADMIN_EXPR}));

            DROP POLICY IF EXISTS {tbl}_update_policy ON {tbl};
            CREATE POLICY {tbl}_update_policy ON {tbl}
              FOR UPDATE USING (({tid_expr}) OR ({_ADMIN_EXPR}))
              WITH CHECK (({tid_expr}) OR ({_ADMIN_EXPR}));
            """
        )

    op.execute(
        f"""
        DROP POLICY IF EXISTS tenant_audit_logs_select_policy ON tenant_audit_logs;
        CREATE POLICY tenant_audit_logs_select_policy ON tenant_audit_logs
          FOR SELECT USING (({tid_expr}) OR ({_ADMIN_EXPR}));

        DROP POLICY IF EXISTS tenant_audit_logs_insert_policy ON tenant_audit_logs;
        CREATE POLICY tenant_audit_logs_insert_policy ON tenant_audit_logs
          FOR INSERT WITH CHECK (({tid_expr}) OR ({_ADMIN_EXPR}));
        """
    )


def downgrade() -> None:
    tid_expr = "tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid"
    tenants_tid = "id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid"
    tenants_uid = (
        "EXISTS (SELECT 1 FROM tenant_users tu WHERE tu.tenant_id = tenants.id "
        "AND tu.user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid "
        "AND tu.is_active = true)"
    )
    tu_uid = "user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid"

    op.execute(
        f"""
        DROP POLICY IF EXISTS tenants_select_policy ON tenants;
        CREATE POLICY tenants_select_policy ON tenants
          FOR SELECT USING (({tenants_tid}) OR ({tenants_uid}));

        DROP POLICY IF EXISTS tenants_insert_policy ON tenants;
        CREATE POLICY tenants_insert_policy ON tenants
          FOR INSERT WITH CHECK ({tenants_tid});

        DROP POLICY IF EXISTS tenants_update_policy ON tenants;
        CREATE POLICY tenants_update_policy ON tenants
          FOR UPDATE USING ({tenants_tid}) WITH CHECK ({tenants_tid});

        DROP POLICY IF EXISTS tenant_users_select_policy ON tenant_users;
        CREATE POLICY tenant_users_select_policy ON tenant_users
          FOR SELECT USING (({tid_expr}) OR ({tu_uid}));

        DROP POLICY IF EXISTS tenant_users_insert_policy ON tenant_users;
        CREATE POLICY tenant_users_insert_policy ON tenant_users
          FOR INSERT WITH CHECK ({tid_expr});

        DROP POLICY IF EXISTS tenant_users_update_policy ON tenant_users;
        CREATE POLICY tenant_users_update_policy ON tenant_users
          FOR UPDATE USING ({tid_expr}) WITH CHECK ({tid_expr});

        DROP POLICY IF EXISTS tenant_isolation_subscriptions ON tenant_subscriptions;
        CREATE POLICY tenant_isolation_subscriptions ON tenant_subscriptions
          USING ({tid_expr}) WITH CHECK ({tid_expr});
        """
    )

    for tbl in ("tenant_pricing_settings", "tenant_alert_rules", "tenant_simulations"):
        op.execute(
            f"""
            DROP POLICY IF EXISTS {tbl}_select_policy ON {tbl};
            CREATE POLICY {tbl}_select_policy ON {tbl} FOR SELECT USING ({tid_expr});

            DROP POLICY IF EXISTS {tbl}_insert_policy ON {tbl};
            CREATE POLICY {tbl}_insert_policy ON {tbl} FOR INSERT WITH CHECK ({tid_expr});

            DROP POLICY IF EXISTS {tbl}_update_policy ON {tbl};
            CREATE POLICY {tbl}_update_policy ON {tbl}
              FOR UPDATE USING ({tid_expr}) WITH CHECK ({tid_expr});
            """
        )

    op.execute(
        f"""
        DROP POLICY IF EXISTS tenant_audit_logs_select_policy ON tenant_audit_logs;
        CREATE POLICY tenant_audit_logs_select_policy ON tenant_audit_logs
          FOR SELECT USING ({tid_expr});

        DROP POLICY IF EXISTS tenant_audit_logs_insert_policy ON tenant_audit_logs;
        CREATE POLICY tenant_audit_logs_insert_policy ON tenant_audit_logs
          FOR INSERT WITH CHECK ({tid_expr});
        """
    )

    op.drop_column("users", "must_change_password")
    op.drop_column("tenants", "deleted_at")
