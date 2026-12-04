"""Esquemas Pydantic para motor de precios BOB, quilatajes, tasas privadas y estadísticas."""

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class KaratPriceOut(BaseModel):
    """Precio calculado por quilataje o pureza medida."""

    code: str
    purity_factor: Decimal
    is_measured: bool
    price_bob_per_gram: Decimal
    price_bob_per_gram_exact: Decimal


class ExchangeRateAppliedOut(BaseModel):
    """Metadatos explícitos del tipo de cambio utilizado en la conversión."""

    rate_type: Literal["OFFICIAL_BCB", "MANUAL_TENANT", "CUSTOM_COMPANY", "REFERENTIAL"]
    rate_bob_per_usd: Decimal
    source_label: str
    official_exchange_rate_id: UUID | None = None
    tenant_exchange_rate_id: UUID | None = None


class CurrentPricingResponse(BaseModel):
    """Precios actuales convertidos a USD/g y BOB/g con desglose por pureza."""

    quote_id: UUID
    symbol: str
    price_oz_usd: Decimal
    bid_oz_usd: Decimal | None
    ask_oz_usd: Decimal | None
    gram_usd: Decimal
    gram_usd_exact: Decimal
    gram_bob_24k: Decimal
    gram_bob_24k_exact: Decimal
    exchange_rate: ExchangeRateAppliedOut
    karat_breakdown: list[KaratPriceOut]
    age_seconds: int
    is_stale: bool
    market_status: Literal["OPEN", "WEEKEND_CLOSED"]
    freshness_status: Literal["FRESH", "MARKET_CLOSED", "STALE"]
    captured_at_utc: datetime


class ConvertedHistoryPointOut(BaseModel):
    """Punto histórico convertido a BOB/g 24K."""

    quote_id: UUID
    captured_at_utc: datetime
    price_oz_usd: Decimal
    gram_usd: Decimal
    gram_bob_24k: Decimal
    change_abs_usd: Decimal | None
    change_pct: Decimal | None


class PeriodStatisticsOut(BaseModel):
    """Estadísticas agregadas exactas en Decimal del período consultado."""

    sample_count: int
    min_oz_usd: Decimal
    max_oz_usd: Decimal
    avg_oz_usd: Decimal
    min_gram_bob_24k: Decimal
    max_gram_bob_24k: Decimal
    avg_gram_bob_24k: Decimal
    period_change_abs_usd: Decimal
    period_change_pct: Decimal


class PricingHistoryResponse(BaseModel):
    """Serie histórica convertida + estadísticas agregadas."""

    exchange_rate: ExchangeRateAppliedOut
    statistics: PeriodStatisticsOut
    points: list[ConvertedHistoryPointOut]


class TenantExchangeRateCreateRequest(BaseModel):
    """Alta de tipo de cambio privado por empresa."""

    rate_type: Literal["REFERENTIAL", "MANUAL_TENANT", "CUSTOM_COMPANY"]
    label: str = Field(min_length=2, max_length=120)
    rate_bob_per_usd: Decimal = Field(gt=0, le=100)
    spread_pct: Decimal | None = Field(default=None, ge=-50, le=50)
    activate: bool = True


class TenantExchangeRateOut(BaseModel):
    """Tipo de cambio privado registrado por la empresa."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    rate_type: str
    label: str
    rate_bob_per_usd: Decimal
    spread_pct: Decimal | None
    effective_from_utc: datetime
    effective_to_utc: datetime | None
    is_active: bool
    created_at: datetime


class TenantPricingSettingsUpdateRequest(BaseModel):
    """Actualización de preferencias comerciales y tipo de cambio activo de la empresa."""

    default_exchange_rate_mode: Literal[
        "OFFICIAL_BCB", "MANUAL_TENANT", "CUSTOM_COMPANY", "REFERENTIAL"
    ]
    active_tenant_exchange_rate_id: UUID | None = None
    default_margin_buy_pct: Decimal = Field(default=Decimal("0"), ge=-50, le=50)
    default_margin_sell_pct: Decimal = Field(default=Decimal("0"), ge=-50, le=50)
    display_decimals_bob: int = Field(default=2, ge=0, le=4)


class TenantExchangeRatesOverviewResponse(BaseModel):
    """Listado de tasas privadas de la empresa + configuración actual."""

    default_exchange_rate_mode: str
    active_tenant_exchange_rate_id: UUID | None
    default_margin_buy_pct: Decimal
    default_margin_sell_pct: Decimal
    display_decimals_bob: int
    rates: list[TenantExchangeRateOut]
