"""Modelos ORM de entidades privadas por empresa (con tenant_id obligatorio y RLS)."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import INET, JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Tenant(Base):
    """Empresa suscriptora (aislada por PostgreSQL RLS usando su id como tenant_id)."""

    __tablename__ = "tenants"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    slug: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    legal_name: Mapped[str] = mapped_column(String(200), nullable=False)
    commercial_name: Mapped[str] = mapped_column(String(200), nullable=False)
    city_focus: Mapped[str] = mapped_column(String(64), nullable=False, default="La Paz")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="ACTIVE")
    plan_code: Mapped[str] = mapped_column(
        String(24), ForeignKey("plan_catalog.code"), nullable=False, default="PRO"
    )
    logo_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class TenantUser(Base):
    """Membresía y rol de un usuario dentro de una empresa específica."""

    __tablename__ = "tenant_users"
    __table_args__ = (
        UniqueConstraint("tenant_id", "user_id"),
        UniqueConstraint("tenant_id", "id"),
        CheckConstraint(
            "role IN ('OWNER', 'ADMIN', 'ANALYST', 'VIEWER')",
            name="valid_tenant_role",
        ),
        Index("ix_tenant_users_user_id", "user_id"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class TenantExchangeRate(Base):
    """Tipos de cambio manuales, referenciales o personalizados configurados por empresa."""

    __tablename__ = "tenant_exchange_rates"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id"),
        CheckConstraint("rate_bob_per_usd > 0", name="rate_bob_per_usd_positive"),
        CheckConstraint(
            "rate_type IN ('REFERENTIAL', 'MANUAL_TENANT', 'CUSTOM_COMPANY')",
            name="valid_tenant_rate_type",
        ),
        Index("ix_tenant_exchange_rates_active", "tenant_id", "is_active", "effective_from_utc"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    rate_type: Mapped[str] = mapped_column(String(24), nullable=False)
    label: Mapped[str] = mapped_column(String(120), nullable=False)
    rate_bob_per_usd: Mapped[Decimal] = mapped_column(Numeric(12, 6), nullable=False)
    spread_pct: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)
    effective_from_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    effective_to_utc: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_by_user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class TenantPricingSetting(Base):
    """Preferencias comerciales y modo de tipo de cambio por empresa."""

    __tablename__ = "tenant_pricing_settings"
    __table_args__ = (
        UniqueConstraint("tenant_id"),
        ForeignKeyConstraint(
            ["tenant_id", "active_tenant_exchange_rate_id"],
            ["tenant_exchange_rates.tenant_id", "tenant_exchange_rates.id"],
            name="fk_tps_tenant_exchange_rate",
        ),
        CheckConstraint(
            "default_exchange_rate_mode IN ("
            "'OFFICIAL_BCB', 'MANUAL_TENANT', 'CUSTOM_COMPANY', 'REFERENTIAL')",
            name="valid_exchange_rate_mode",
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    default_exchange_rate_mode: Mapped[str] = mapped_column(
        String(24), nullable=False, default="OFFICIAL_BCB"
    )
    active_tenant_exchange_rate_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True
    )
    default_margin_buy_pct: Mapped[Decimal] = mapped_column(
        Numeric(8, 4), nullable=False, default=Decimal("0")
    )
    default_margin_sell_pct: Mapped[Decimal] = mapped_column(
        Numeric(8, 4), nullable=False, default=Decimal("0")
    )
    display_decimals_bob: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=2)
    updated_by_user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class TenantAlertRule(Base):
    """Reglas privadas de alertas por empresa con estado de rearme."""

    __tablename__ = "tenant_alert_rules"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id"),
        CheckConstraint(
            "trigger_state IN ('ARMED', 'TRIGGERED')",
            name="valid_alert_trigger_state",
        ),
        Index("ix_tenant_alert_rules_enabled", "tenant_id", "is_enabled"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    rule_type: Mapped[str] = mapped_column(String(32), nullable=False)
    metric_unit: Mapped[str] = mapped_column(String(24), nullable=False, default="USD_OZ")
    purity_factor: Mapped[Decimal | None] = mapped_column(Numeric(6, 4), nullable=True)
    threshold_value: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    hysteresis_value: Mapped[Decimal] = mapped_column(
        Numeric(18, 6), nullable=False, default=Decimal("0")
    )
    cooldown_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    trigger_state: Mapped[str] = mapped_column(String(16), nullable=False, default="ARMED")
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_triggered_at_utc: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_by_user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class TenantAlertEvent(Base):
    """Eventos internos de alertas disparadas por empresa (FK compuesta a regla)."""

    __tablename__ = "tenant_alert_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "rule_id"],
            ["tenant_alert_rules.tenant_id", "tenant_alert_rules.id"],
            name="fk_tae_tenant_rule",
        ),
        Index("ix_tenant_alert_events_unread", "tenant_id", "is_read", "triggered_at_utc"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    rule_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    market_quote_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("market_quotes.id"), nullable=True
    )
    triggered_value: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    triggered_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    read_at_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    read_by_user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=True
    )


class TenantSimulation(Base):
    """Simulaciones comerciales privadas e inmutables por empresa."""

    __tablename__ = "tenant_simulations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "tenant_exchange_rate_id"],
            ["tenant_exchange_rates.tenant_id", "tenant_exchange_rates.id"],
            name="fk_ts_tenant_exchange_rate",
        ),
        CheckConstraint("weight_grams > 0", name="weight_grams_positive"),
        CheckConstraint(
            "purity_factor_used > 0 AND purity_factor_used <= 1",
            name="purity_factor_used_range",
        ),
        Index("ix_tenant_simulations_created", "tenant_id", "created_at_utc"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    created_by_user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    operation_side: Mapped[str] = mapped_column(String(8), nullable=False)
    city_context: Mapped[str] = mapped_column(String(24), nullable=False, default="LA_PAZ")
    weight_grams: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    karat_code: Mapped[str | None] = mapped_column(String(8), nullable=True)
    purity_factor_used: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    purity_source: Mapped[str] = mapped_column(String(16), nullable=False)
    market_quote_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("market_quotes.id"), nullable=False
    )
    spot_oz_usd: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    exchange_rate_type: Mapped[str] = mapped_column(String(24), nullable=False)
    exchange_rate_used: Mapped[Decimal] = mapped_column(Numeric(12, 6), nullable=False)
    official_exchange_rate_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("official_exchange_rates.id"), nullable=True
    )
    tenant_exchange_rate_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True
    )
    theoretical_gram_bob: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    pure_equivalent_grams: Mapped[Decimal] = mapped_column(Numeric(14, 6), nullable=False)
    margin_pct: Mapped[Decimal] = mapped_column(
        Numeric(8, 4), nullable=False, default=Decimal("0")
    )
    total_bob: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class TenantAuditLog(Base):
    """Bitácora inmutable de auditoría por empresa."""

    __tablename__ = "tenant_audit_logs"
    __table_args__ = (Index("ix_tenant_audit_logs_created", "tenant_id", "created_at_utc"),)

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    actor_user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=True
    )
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    before_state: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    after_state: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    ip_address: Mapped[str | None] = mapped_column(INET, nullable=True)
    created_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class TenantSubscription(Base):
    """Historial de suscripciones y cambios de plan por empresa bajo RLS."""

    __tablename__ = "tenant_subscriptions"
    __table_args__ = (Index("ix_tenant_subscriptions_tenant", "tenant_id", "starts_at"),)

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    plan_code: Mapped[str] = mapped_column(
        String(24), ForeignKey("plan_catalog.code"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="ACTIVE")
    starts_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by_user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
