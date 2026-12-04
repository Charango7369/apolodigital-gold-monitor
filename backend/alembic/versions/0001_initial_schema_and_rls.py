"""Esquema inicial global y multi-tenant con PostgreSQL RLS.

Revision ID: 0001_initial_schema_and_rls
Revises:
Create Date: 2026-12-03 08:15:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0001_initial_schema_and_rls"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


_TENANT_SCOPED_TABLES: tuple[str, ...] = (
    "tenant_users",
    "tenant_exchange_rates",
    "tenant_pricing_settings",
    "tenant_alert_rules",
    "tenant_alert_events",
    "tenant_simulations",
)


def _create_rls_policies(table_name: str, tenant_col: str = "tenant_id") -> None:
    op.execute(f"ALTER TABLE {table_name} ENABLE ROW LEVEL SECURITY;")
    op.execute(f"ALTER TABLE {table_name} FORCE ROW LEVEL SECURITY;")
    expr = f"{tenant_col} = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid"
    op.execute(
        f"CREATE POLICY {table_name}_select_policy ON {table_name} "
        f"FOR SELECT USING ({expr});"
    )
    op.execute(
        f"CREATE POLICY {table_name}_insert_policy ON {table_name} "
        f"FOR INSERT WITH CHECK ({expr});"
    )
    op.execute(
        f"CREATE POLICY {table_name}_update_policy ON {table_name} "
        f"FOR UPDATE USING ({expr}) WITH CHECK ({expr});"
    )
    op.execute(
        f"CREATE POLICY {table_name}_delete_policy ON {table_name} "
        f"FOR DELETE USING ({expr});"
    )


def upgrade() -> None:
    # --- Tablas Globales ---
    op.create_table(
        "providers",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("base_url", sa.String(length=255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("monthly_quota_limit", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_providers")),
        sa.UniqueConstraint("code", name=op.f("uq_providers_code")),
    )

    op.create_table(
        "market_quote_fetches",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("provider_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("bucket_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("http_status", sa.Integer(), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("raw_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "fetched_at_utc",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["provider_id"],
            ["providers.id"],
            name=op.f("fk_market_quote_fetches_provider_id_providers"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_market_quote_fetches")),
    )
    op.create_index(
        "ix_market_quote_fetches_fetched_at",
        "market_quote_fetches",
        ["fetched_at_utc"],
        unique=False,
    )
    op.create_index(
        "ix_market_quote_fetches_provider_bucket",
        "market_quote_fetches",
        ["provider_id", "bucket_utc"],
        unique=False,
    )
    op.execute(
        "CREATE UNIQUE INDEX uq_market_quote_fetches_success_bucket "
        "ON market_quote_fetches (provider_id, bucket_utc) "
        "WHERE status IN ('SUCCESS_NEW', 'SUCCESS_UNCHANGED');"
    )

    op.create_table(
        "market_quotes",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("provider_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("fetch_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("symbol", sa.String(length=16), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("price_oz_usd", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("bid_oz_usd", sa.Numeric(precision=18, scale=6), nullable=True),
        sa.Column("ask_oz_usd", sa.Numeric(precision=18, scale=6), nullable=True),
        sa.Column("high_oz_usd", sa.Numeric(precision=18, scale=6), nullable=True),
        sa.Column("low_oz_usd", sa.Numeric(precision=18, scale=6), nullable=True),
        sa.Column("change_abs_usd", sa.Numeric(precision=18, scale=6), nullable=True),
        sa.Column("change_pct", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("change_source", sa.String(length=32), nullable=False),
        sa.Column("provider_http_date_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "captured_at_utc",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("price_oz_usd > 0", name=op.f("ck_market_quotes_price_oz_usd_positive")),
        sa.CheckConstraint(
            "bid_oz_usd IS NULL OR bid_oz_usd > 0",
            name=op.f("ck_market_quotes_bid_oz_usd_positive"),
        ),
        sa.CheckConstraint(
            "ask_oz_usd IS NULL OR ask_oz_usd > 0",
            name=op.f("ck_market_quotes_ask_oz_usd_positive"),
        ),
        sa.ForeignKeyConstraint(
            ["fetch_id"],
            ["market_quote_fetches.id"],
            name=op.f("fk_market_quotes_fetch_id_market_quote_fetches"),
        ),
        sa.ForeignKeyConstraint(
            ["provider_id"],
            ["providers.id"],
            name=op.f("fk_market_quotes_provider_id_providers"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_market_quotes")),
        sa.UniqueConstraint("fetch_id", name=op.f("uq_market_quotes_fetch_id")),
    )
    op.create_index(
        "ix_market_quotes_symbol_captured",
        "market_quotes",
        ["symbol", "captured_at_utc"],
        unique=False,
    )

    op.create_table(
        "official_exchange_rates",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_code", sa.String(length=20), nullable=False),
        sa.Column("currency_pair", sa.String(length=16), nullable=False),
        sa.Column("effective_date", sa.Date(), nullable=False),
        sa.Column("official_rate", sa.Numeric(precision=12, scale=6), nullable=False),
        sa.Column("buy_rate", sa.Numeric(precision=12, scale=6), nullable=True),
        sa.Column("sell_rate", sa.Numeric(precision=12, scale=6), nullable=True),
        sa.Column("table_number", sa.String(length=64), nullable=True),
        sa.Column("ingestion_method", sa.String(length=32), nullable=False),
        sa.Column(
            "captured_at_utc",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "official_rate > 0",
            name=op.f("ck_official_exchange_rates_official_rate_positive"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_official_exchange_rates")),
        sa.UniqueConstraint(
            "source_code",
            "currency_pair",
            "effective_date",
            name="uq_official_exchange_rates_source_pair_date",
        ),
    )
    op.create_index(
        "ix_official_exchange_rates_effective_date",
        "official_exchange_rates",
        ["effective_date"],
        unique=False,
    )

    op.create_table(
        "purity_catalog",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("karat_code", sa.String(length=8), nullable=False),
        sa.Column("label", sa.String(length=64), nullable=False),
        sa.Column("theoretical_factor", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "theoretical_factor > 0 AND theoretical_factor <= 1",
            name=op.f("ck_purity_catalog_theoretical_factor_range"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_purity_catalog")),
        sa.UniqueConstraint("karat_code", name=op.f("uq_purity_catalog_karat_code")),
    )

    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("full_name", sa.String(length=160), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("is_platform_admin", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("email", name=op.f("uq_users_email")),
    )
    op.execute("CREATE UNIQUE INDEX uq_users_lower_email ON users (lower(email));")

    # --- Tablas Privadas Multi-Tenant ---
    op.create_table(
        "tenants",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column("legal_name", sa.String(length=200), nullable=False),
        sa.Column("commercial_name", sa.String(length=200), nullable=False),
        sa.Column("city_focus", sa.String(length=64), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tenants")),
        sa.UniqueConstraint("slug", name=op.f("uq_tenants_slug")),
    )

    op.create_table(
        "tenant_users",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "role IN ('OWNER', 'ADMIN', 'ANALYST', 'VIEWER')",
            name=op.f("ck_tenant_users_valid_tenant_role"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            name=op.f("fk_tenant_users_tenant_id_tenants"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_tenant_users_user_id_users"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tenant_users")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_tenant_users_tenant_id_id"),
        sa.UniqueConstraint("tenant_id", "user_id", name="uq_tenant_users_tenant_user"),
    )
    op.create_index("ix_tenant_users_user_id", "tenant_users", ["user_id"], unique=False)

    op.create_table(
        "tenant_exchange_rates",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("rate_type", sa.String(length=24), nullable=False),
        sa.Column("label", sa.String(length=120), nullable=False),
        sa.Column("rate_bob_per_usd", sa.Numeric(precision=12, scale=6), nullable=False),
        sa.Column("spread_pct", sa.Numeric(precision=8, scale=4), nullable=True),
        sa.Column(
            "effective_from_utc",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("effective_to_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "rate_bob_per_usd > 0",
            name=op.f("ck_tenant_exchange_rates_rate_bob_per_usd_positive"),
        ),
        sa.CheckConstraint(
            "rate_type IN ('REFERENTIAL', 'MANUAL_TENANT', 'CUSTOM_COMPANY')",
            name=op.f("ck_tenant_exchange_rates_valid_tenant_rate_type"),
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name=op.f("fk_tenant_exchange_rates_created_by_user_id_users"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            name=op.f("fk_tenant_exchange_rates_tenant_id_tenants"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tenant_exchange_rates")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_tenant_exchange_rates_tenant_id_id"),
    )
    op.create_index(
        "ix_tenant_exchange_rates_active",
        "tenant_exchange_rates",
        ["tenant_id", "is_active", "effective_from_utc"],
        unique=False,
    )

    op.create_table(
        "tenant_pricing_settings",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("default_exchange_rate_mode", sa.String(length=24), nullable=False),
        sa.Column("active_tenant_exchange_rate_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("default_margin_buy_pct", sa.Numeric(precision=8, scale=4), nullable=False),
        sa.Column("default_margin_sell_pct", sa.Numeric(precision=8, scale=4), nullable=False),
        sa.Column("display_decimals_bob", sa.SmallInteger(), nullable=False),
        sa.Column("updated_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "default_exchange_rate_mode IN ("
            "'OFFICIAL_BCB', 'MANUAL_TENANT', 'CUSTOM_COMPANY', 'REFERENTIAL')",
            name=op.f("ck_tenant_pricing_settings_valid_exchange_rate_mode"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "active_tenant_exchange_rate_id"],
            ["tenant_exchange_rates.tenant_id", "tenant_exchange_rates.id"],
            name="fk_tps_tenant_exchange_rate",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            name=op.f("fk_tenant_pricing_settings_tenant_id_tenants"),
        ),
        sa.ForeignKeyConstraint(
            ["updated_by_user_id"],
            ["users.id"],
            name=op.f("fk_tenant_pricing_settings_updated_by_user_id_users"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tenant_pricing_settings")),
        sa.UniqueConstraint("tenant_id", name=op.f("uq_tenant_pricing_settings_tenant_id")),
    )

    op.create_table(
        "tenant_alert_rules",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("rule_type", sa.String(length=32), nullable=False),
        sa.Column("metric_unit", sa.String(length=24), nullable=False),
        sa.Column("purity_factor", sa.Numeric(precision=6, scale=4), nullable=True),
        sa.Column("threshold_value", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("hysteresis_value", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("cooldown_minutes", sa.Integer(), nullable=False),
        sa.Column("trigger_state", sa.String(length=16), nullable=False),
        sa.Column("is_enabled", sa.Boolean(), nullable=False),
        sa.Column("last_triggered_at_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "trigger_state IN ('ARMED', 'TRIGGERED')",
            name=op.f("ck_tenant_alert_rules_valid_alert_trigger_state"),
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name=op.f("fk_tenant_alert_rules_created_by_user_id_users"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            name=op.f("fk_tenant_alert_rules_tenant_id_tenants"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tenant_alert_rules")),
        sa.UniqueConstraint("tenant_id", "id", name="uq_tenant_alert_rules_tenant_id_id"),
    )
    op.create_index(
        "ix_tenant_alert_rules_enabled",
        "tenant_alert_rules",
        ["tenant_id", "is_enabled"],
        unique=False,
    )

    op.create_table(
        "tenant_alert_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("rule_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("market_quote_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("triggered_value", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column(
            "triggered_at_utc",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("is_read", sa.Boolean(), nullable=False),
        sa.Column("read_at_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("read_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["market_quote_id"],
            ["market_quotes.id"],
            name=op.f("fk_tenant_alert_events_market_quote_id_market_quotes"),
        ),
        sa.ForeignKeyConstraint(
            ["read_by_user_id"],
            ["users.id"],
            name=op.f("fk_tenant_alert_events_read_by_user_id_users"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "rule_id"],
            ["tenant_alert_rules.tenant_id", "tenant_alert_rules.id"],
            name="fk_tae_tenant_rule",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            name=op.f("fk_tenant_alert_events_tenant_id_tenants"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tenant_alert_events")),
    )
    op.create_index(
        "ix_tenant_alert_events_unread",
        "tenant_alert_events",
        ["tenant_id", "is_read", "triggered_at_utc"],
        unique=False,
    )

    op.create_table(
        "tenant_simulations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("operation_side", sa.String(length=8), nullable=False),
        sa.Column("city_context", sa.String(length=24), nullable=False),
        sa.Column("weight_grams", sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column("karat_code", sa.String(length=8), nullable=True),
        sa.Column("purity_factor_used", sa.Numeric(precision=6, scale=4), nullable=False),
        sa.Column("purity_source", sa.String(length=16), nullable=False),
        sa.Column("market_quote_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("spot_oz_usd", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("exchange_rate_type", sa.String(length=24), nullable=False),
        sa.Column("exchange_rate_used", sa.Numeric(precision=12, scale=6), nullable=False),
        sa.Column("official_exchange_rate_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("tenant_exchange_rate_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("theoretical_gram_bob", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("pure_equivalent_grams", sa.Numeric(precision=14, scale=6), nullable=False),
        sa.Column("margin_pct", sa.Numeric(precision=8, scale=4), nullable=False),
        sa.Column("total_bob", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at_utc",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "weight_grams > 0",
            name=op.f("ck_tenant_simulations_weight_grams_positive"),
        ),
        sa.CheckConstraint(
            "purity_factor_used > 0 AND purity_factor_used <= 1",
            name=op.f("ck_tenant_simulations_purity_factor_used_range"),
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name=op.f("fk_tenant_simulations_created_by_user_id_users"),
        ),
        sa.ForeignKeyConstraint(
            ["market_quote_id"],
            ["market_quotes.id"],
            name=op.f("fk_tenant_simulations_market_quote_id_market_quotes"),
        ),
        sa.ForeignKeyConstraint(
            ["official_exchange_rate_id"],
            ["official_exchange_rates.id"],
            name=op.f("fk_tenant_simulations_official_exchange_rate_id_official_exchange_rates"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "tenant_exchange_rate_id"],
            ["tenant_exchange_rates.tenant_id", "tenant_exchange_rates.id"],
            name="fk_ts_tenant_exchange_rate",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            name=op.f("fk_tenant_simulations_tenant_id_tenants"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tenant_simulations")),
    )
    op.create_index(
        "ix_tenant_simulations_created",
        "tenant_simulations",
        ["tenant_id", "created_at_utc"],
        unique=False,
    )

    op.create_table(
        "tenant_audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("entity_type", sa.String(length=64), nullable=False),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("before_state", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("after_state", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("ip_address", postgresql.INET(), nullable=True),
        sa.Column(
            "created_at_utc",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name=op.f("fk_tenant_audit_logs_actor_user_id_users"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            name=op.f("fk_tenant_audit_logs_tenant_id_tenants"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tenant_audit_logs")),
    )
    op.create_index(
        "ix_tenant_audit_logs_created",
        "tenant_audit_logs",
        ["tenant_id", "created_at_utc"],
        unique=False,
    )

    # --- Políticas PostgreSQL Row Level Security (RLS) ---
    op.execute("ALTER TABLE tenants ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE tenants FORCE ROW LEVEL SECURITY;")
    tenants_tid_expr = "id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid"
    tenants_uid_expr = (
        "NULLIF(current_setting('app.current_user_id', true), '')::uuid IS NOT NULL "
        "AND EXISTS ("
        "SELECT 1 FROM tenant_users tu "
        "WHERE tu.tenant_id = tenants.id "
        "AND tu.user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid "
        "AND tu.is_active = true)"
    )
    op.execute(
        f"CREATE POLICY tenants_select_policy ON tenants "
        f"FOR SELECT USING (({tenants_tid_expr}) OR ({tenants_uid_expr}));"
    )
    op.execute(
        f"CREATE POLICY tenants_insert_policy ON tenants "
        f"FOR INSERT WITH CHECK ({tenants_tid_expr});"
    )
    op.execute(
        f"CREATE POLICY tenants_update_policy ON tenants "
        f"FOR UPDATE USING ({tenants_tid_expr}) WITH CHECK ({tenants_tid_expr});"
    )
    op.execute(
        f"CREATE POLICY tenants_delete_policy ON tenants "
        f"FOR DELETE USING ({tenants_tid_expr});"
    )

    op.execute("ALTER TABLE tenant_users ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE tenant_users FORCE ROW LEVEL SECURITY;")
    tu_tid_expr = "tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid"
    tu_uid_expr = "user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid"
    op.execute(
        f"CREATE POLICY tenant_users_select_policy ON tenant_users "
        f"FOR SELECT USING (({tu_tid_expr}) OR ({tu_uid_expr}));"
    )
    op.execute(
        f"CREATE POLICY tenant_users_insert_policy ON tenant_users "
        f"FOR INSERT WITH CHECK ({tu_tid_expr});"
    )
    op.execute(
        f"CREATE POLICY tenant_users_update_policy ON tenant_users "
        f"FOR UPDATE USING ({tu_tid_expr}) WITH CHECK ({tu_tid_expr});"
    )
    op.execute(
        f"CREATE POLICY tenant_users_delete_policy ON tenant_users "
        f"FOR DELETE USING ({tu_tid_expr});"
    )

    for table_name in _TENANT_SCOPED_TABLES:
        if table_name != "tenant_users":
            _create_rls_policies(table_name, tenant_col="tenant_id")

    # tenant_audit_logs es estrictamente append-only (solo SELECT e INSERT permitidos por RLS)
    op.execute("ALTER TABLE tenant_audit_logs ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE tenant_audit_logs FORCE ROW LEVEL SECURITY;")
    audit_expr = "tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid"
    op.execute(
        f"CREATE POLICY tenant_audit_logs_select_policy ON tenant_audit_logs "
        f"FOR SELECT USING ({audit_expr});"
    )
    op.execute(
        f"CREATE POLICY tenant_audit_logs_insert_policy ON tenant_audit_logs "
        f"FOR INSERT WITH CHECK ({audit_expr});"
    )

    # Función acotada SECURITY DEFINER para resolver membresías activas en login/switch-tenant
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app_auth_user_memberships(p_user_id uuid)
        RETURNS TABLE (
            tenant_id uuid,
            tenant_slug varchar,
            commercial_name varchar,
            city_focus varchar,
            role varchar
        )
        LANGUAGE sql
        SECURITY DEFINER
        STABLE
        SET search_path = public, pg_catalog
        AS $$
            SELECT
                t.id AS tenant_id,
                t.slug AS tenant_slug,
                t.commercial_name AS commercial_name,
                t.city_focus AS city_focus,
                tu.role AS role
            FROM tenant_users tu
            INNER JOIN tenants t ON t.id = tu.tenant_id
            WHERE tu.user_id = p_user_id
              AND tu.is_active = true
              AND t.is_active = true
            ORDER BY t.commercial_name ASC;
        $$;
        """
    )

    # Semilla inicial de catálogos globales
    op.execute(
        """
        INSERT INTO providers (id, code, name, base_url, is_active, monthly_quota_limit)
        VALUES
            ('10000000-0000-0000-0000-000000000001', 'goldapi', 'GoldAPI.net',
             'https://app.goldapi.net', true, 100),
            ('10000000-0000-0000-0000-000000000002', 'bcb', 'Banco Central de Bolivia',
             'https://www.bcb.gob.bo', true, NULL);
        """
    )
    op.execute(
        """
        INSERT INTO purity_catalog (id, karat_code, label, theoretical_factor, sort_order)
        VALUES
            ('20000000-0000-0000-0000-000000000024', '24K', 'Oro Fino 24K', 1.0000, 1),
            ('20000000-0000-0000-0000-000000000022', '22K', 'Oro 22K', 0.9167, 2),
            ('20000000-0000-0000-0000-000000000018', '18K', 'Oro 18K', 0.7500, 3),
            ('20000000-0000-0000-0000-000000000014', '14K', 'Oro 14K', 0.5833, 4),
            ('20000000-0000-0000-0000-000000000010', '10K', 'Oro 10K', 0.4167, 5);
        """
    )

    # Permisos mínimos para el rol runtime (si existe en la instancia)
    op.execute(
        """
        REVOKE ALL ON FUNCTION app_auth_user_memberships(uuid) FROM PUBLIC;
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'goldmonitor_app') THEN
                GRANT USAGE ON SCHEMA public TO goldmonitor_app;
                GRANT EXECUTE ON FUNCTION app_auth_user_memberships(uuid) TO goldmonitor_app;
                GRANT SELECT, INSERT ON
                    market_quote_fetches,
                    market_quotes,
                    official_exchange_rates,
                    tenant_simulations,
                    tenant_audit_logs
                TO goldmonitor_app;
                GRANT SELECT, INSERT, UPDATE ON
                    providers,
                    purity_catalog,
                    users,
                    tenants,
                    tenant_users,
                    tenant_exchange_rates,
                    tenant_pricing_settings,
                    tenant_alert_rules,
                    tenant_alert_events
                TO goldmonitor_app;
                GRANT DELETE ON tenant_alert_rules TO goldmonitor_app;
            END IF;
        END
        $$;
        """
    )


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS tenants_select_policy ON tenants;")
    op.execute("DROP FUNCTION IF EXISTS app_auth_user_memberships(uuid);")

    op.drop_index("ix_tenant_audit_logs_created", table_name="tenant_audit_logs")
    op.drop_table("tenant_audit_logs")

    op.drop_index("ix_tenant_simulations_created", table_name="tenant_simulations")
    op.drop_table("tenant_simulations")

    op.drop_index("ix_tenant_alert_events_unread", table_name="tenant_alert_events")
    op.drop_table("tenant_alert_events")

    op.drop_index("ix_tenant_alert_rules_enabled", table_name="tenant_alert_rules")
    op.drop_table("tenant_alert_rules")

    op.drop_table("tenant_pricing_settings")

    op.drop_index("ix_tenant_exchange_rates_active", table_name="tenant_exchange_rates")
    op.drop_table("tenant_exchange_rates")

    op.drop_index("ix_tenant_users_user_id", table_name="tenant_users")
    op.drop_table("tenant_users")

    op.drop_table("tenants")

    op.execute("DROP INDEX IF EXISTS uq_users_lower_email;")
    op.drop_table("users")

    op.drop_table("purity_catalog")

    op.drop_index("ix_official_exchange_rates_effective_date", table_name="official_exchange_rates")
    op.drop_table("official_exchange_rates")

    op.drop_index("ix_market_quotes_symbol_captured", table_name="market_quotes")
    op.drop_table("market_quotes")

    op.execute("DROP INDEX IF EXISTS uq_market_quote_fetches_success_bucket;")
    op.drop_index("ix_market_quote_fetches_provider_bucket", table_name="market_quote_fetches")
    op.drop_index("ix_market_quote_fetches_fetched_at", table_name="market_quote_fetches")
    op.drop_table("market_quote_fetches")

    op.drop_table("providers")
