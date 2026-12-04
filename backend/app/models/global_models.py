"""Modelos ORM de entidades globales (sin tenant_id)."""

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Provider(Base):
    """Catálogo global de proveedores externos (GoldAPI, BCB)."""

    __tablename__ = "providers"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(String(40), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    base_url: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    monthly_quota_limit: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class MarketQuoteFetch(Base):
    """Registro auditable de cada ejecución de consulta al proveedor internacional."""

    __tablename__ = "market_quote_fetches"
    __table_args__ = (
        Index("ix_market_quote_fetches_fetched_at", "fetched_at_utc"),
        Index("ix_market_quote_fetches_provider_bucket", "provider_id", "bucket_utc"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    provider_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("providers.id"), nullable=False
    )
    bucket_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_payload: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    fetched_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class MarketQuote(Base):
    """Histórico global inmutable de cotizaciones XAU/USD."""

    __tablename__ = "market_quotes"
    __table_args__ = (
        CheckConstraint("price_oz_usd > 0", name="price_oz_usd_positive"),
        CheckConstraint(
            "bid_oz_usd IS NULL OR bid_oz_usd > 0",
            name="bid_oz_usd_positive",
        ),
        CheckConstraint(
            "ask_oz_usd IS NULL OR ask_oz_usd > 0",
            name="ask_oz_usd_positive",
        ),
        Index("ix_market_quotes_symbol_captured", "symbol", "captured_at_utc"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    provider_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("providers.id"), nullable=False
    )
    fetch_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("market_quote_fetches.id"), nullable=False, unique=True
    )
    symbol: Mapped[str] = mapped_column(String(16), nullable=False, default="XAUUSD")
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    price_oz_usd: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    bid_oz_usd: Mapped[Decimal | None] = mapped_column(Numeric(18, 6), nullable=True)
    ask_oz_usd: Mapped[Decimal | None] = mapped_column(Numeric(18, 6), nullable=True)
    high_oz_usd: Mapped[Decimal | None] = mapped_column(Numeric(18, 6), nullable=True)
    low_oz_usd: Mapped[Decimal | None] = mapped_column(Numeric(18, 6), nullable=True)
    change_abs_usd: Mapped[Decimal | None] = mapped_column(Numeric(18, 6), nullable=True)
    change_pct: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    change_source: Mapped[str] = mapped_column(
        String(32), nullable=False, default="COMPUTED_INTERNAL"
    )
    provider_http_date_utc: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    captured_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class OfficialExchangeRate(Base):
    """Serie histórica global de tipo de cambio oficial del BCB."""

    __tablename__ = "official_exchange_rates"
    __table_args__ = (
        UniqueConstraint("source_code", "currency_pair", "effective_date"),
        CheckConstraint("official_rate > 0", name="official_rate_positive"),
        Index("ix_official_exchange_rates_effective_date", "effective_date"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    source_code: Mapped[str] = mapped_column(String(20), nullable=False, default="BCB")
    currency_pair: Mapped[str] = mapped_column(String(16), nullable=False, default="USD_BOB")
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    official_rate: Mapped[Decimal] = mapped_column(Numeric(12, 6), nullable=False)
    buy_rate: Mapped[Decimal | None] = mapped_column(Numeric(12, 6), nullable=True)
    sell_rate: Mapped[Decimal | None] = mapped_column(Numeric(12, 6), nullable=True)
    table_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    ingestion_method: Mapped[str] = mapped_column(String(32), nullable=False, default="AUTO_BCB")
    captured_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class PurityCatalog(Base):
    """Catálogo global de quilatajes y factores teóricos de pureza."""

    __tablename__ = "purity_catalog"
    __table_args__ = (
        CheckConstraint(
            "theoretical_factor > 0 AND theoretical_factor <= 1",
            name="theoretical_factor_range",
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    karat_code: Mapped[str] = mapped_column(String(8), nullable=False, unique=True)
    label: Mapped[str] = mapped_column(String(64), nullable=False)
    theoretical_factor: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False)


class User(Base):
    """Identidades globales de usuarios; los permisos residen en tenant_users."""

    __tablename__ = "users"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_platform_admin: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
