"""Planes SaaS, suscripciones por tenant, refresh tokens, login_attempts y auditoría global.

Revision ID: 0004_saas_security_and_plans
Revises: 0003_worker_tenant_registry
Create Date: 2026-12-06 06:05:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0004_saas_security_and_plans"
down_revision: str | Sequence[str] | None = "0003_worker_tenant_registry"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "plan_catalog",
        sa.Column("code", sa.String(length=24), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("max_users", sa.Integer(), nullable=True),
        sa.Column("max_alerts", sa.Integer(), nullable=True),
        sa.Column("history_days", sa.Integer(), nullable=True),
        sa.Column(
            "excel_export_enabled", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column(
            "api_access_enabled", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column(
            "whatsapp_enabled", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column(
            "advanced_api_enabled", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column(
            "custom_integrations_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "priority_support", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.PrimaryKeyConstraint("code", name=op.f("pk_plan_catalog")),
    )

    op.execute(
        """
        INSERT INTO plan_catalog (
            code, name, max_users, max_alerts, history_days,
            excel_export_enabled, api_access_enabled, whatsapp_enabled,
            advanced_api_enabled, custom_integrations_enabled, priority_support
        )
        VALUES
            ('FREE', 'Plan Free', 1, 2, 7, false, false, false, false, false, false),
            ('BASIC', 'Plan Basic', 3, 10, 90, false, false, false, false, false, false),
            ('PRO', 'Plan Pro', 10, 50, 365, true, true, true, false, false, false),
            ('ENTERPRISE', 'Plan Enterprise', NULL, NULL, NULL, true, true, true, true, true, true)
        ON CONFLICT (code) DO NOTHING;
        """
    )

    op.add_column(
        "tenants",
        sa.Column("status", sa.String(length=24), nullable=False, server_default="ACTIVE"),
    )
    op.add_column(
        "tenants",
        sa.Column("plan_code", sa.String(length=24), nullable=False, server_default="PRO"),
    )
    op.add_column("tenants", sa.Column("logo_url", sa.Text(), nullable=True))
    op.add_column("tenants", sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True))
    op.create_foreign_key(
        op.f("fk_tenants_plan_code_plan_catalog"),
        "tenants",
        "plan_catalog",
        ["plan_code"],
        ["code"],
    )

    op.create_table(
        "tenant_subscriptions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("plan_code", sa.String(length=24), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="ACTIVE"),
        sa.Column(
            "starts_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["tenants.id"], name=op.f("fk_tenant_subscriptions_tenant_id_tenants")
        ),
        sa.ForeignKeyConstraint(
            ["plan_code"],
            ["plan_catalog.code"],
            name=op.f("fk_tenant_subscriptions_plan_code_plan_catalog"),
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name=op.f("fk_tenant_subscriptions_created_by_user_id_users"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tenant_subscriptions")),
    )
    op.create_index(
        "ix_tenant_subscriptions_tenant",
        "tenant_subscriptions",
        ["tenant_id", "starts_at"],
    )

    op.execute(
        """
        ALTER TABLE tenant_subscriptions ENABLE ROW LEVEL SECURITY;
        ALTER TABLE tenant_subscriptions FORCE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_subscriptions ON tenant_subscriptions
          USING (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid)
          WITH CHECK (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid);
        """
    )

    op.create_table(
        "refresh_tokens",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_refresh_tokens_user_id_users")
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["tenants.id"], name=op.f("fk_refresh_tokens_tenant_id_tenants")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_refresh_tokens")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_refresh_tokens_token_hash")),
    )
    op.create_index("ix_refresh_tokens_user", "refresh_tokens", ["user_id", "revoked_at"])

    op.create_table(
        "login_attempts",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("ip_address", postgresql.INET(), nullable=True),
        sa.Column("success", sa.Boolean(), nullable=False),
        sa.Column("failure_reason", sa.String(length=120), nullable=True),
        sa.Column(
            "attempted_at_utc",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_login_attempts")),
    )
    op.create_index(
        "ix_login_attempts_email_time",
        "login_attempts",
        ["email", "attempted_at_utc"],
    )

    op.create_table(
        "platform_audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("target_tenant_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("entity_type", sa.String(length=64), nullable=False),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("details_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("ip_address", postgresql.INET(), nullable=True),
        sa.Column(
            "created_at_utc",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name=op.f("fk_platform_audit_logs_actor_user_id_users"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_platform_audit_logs")),
    )
    op.create_index(
        "ix_platform_audit_logs_created",
        "platform_audit_logs",
        ["created_at_utc"],
    )

    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'goldmonitor_app') THEN
                GRANT SELECT ON plan_catalog TO goldmonitor_app;
                GRANT SELECT, INSERT, UPDATE, DELETE ON tenant_subscriptions TO goldmonitor_app;
                GRANT SELECT, INSERT, UPDATE, DELETE ON refresh_tokens TO goldmonitor_app;
                GRANT SELECT, INSERT ON login_attempts TO goldmonitor_app;
                GRANT SELECT, INSERT ON platform_audit_logs TO goldmonitor_app;
            END IF;
        END
        $$;
        """
    )


def downgrade() -> None:
    op.drop_index("ix_platform_audit_logs_created", table_name="platform_audit_logs")
    op.drop_table("platform_audit_logs")
    op.drop_index("ix_login_attempts_email_time", table_name="login_attempts")
    op.drop_table("login_attempts")
    op.drop_index("ix_refresh_tokens_user", table_name="refresh_tokens")
    op.drop_table("refresh_tokens")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_subscriptions ON tenant_subscriptions;")
    op.drop_index("ix_tenant_subscriptions_tenant", table_name="tenant_subscriptions")
    op.drop_table("tenant_subscriptions")
    op.drop_constraint(op.f("fk_tenants_plan_code_plan_catalog"), "tenants", type_="foreignkey")
    op.drop_column("tenants", "expires_at")
    op.drop_column("tenants", "logo_url")
    op.drop_column("tenants", "plan_code")
    op.drop_column("tenants", "status")
    op.drop_table("plan_catalog")
