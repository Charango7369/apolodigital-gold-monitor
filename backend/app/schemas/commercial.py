"""Esquemas Pydantic para calculadora de pureza y simulador comercial."""

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.pricing import ExchangeRateAppliedOut

CityContextLiteral = Literal["LA_PAZ", "APOLO", "MAPIRI", "GUANAY", "TEOPONTE", "OTHER"]


class CommercialCalculateRequest(BaseModel):
    """Entrada para cálculo inmediato o simulación comercial persistida."""

    operation_side: Literal["BUY", "SELL"] = "BUY"
    city_context: CityContextLiteral = "LA_PAZ"
    weight_grams: Decimal = Field(gt=0, le=1_000_000)
    karat_code: Literal["24K", "22K", "18K", "14K", "10K"] | None = "24K"
    measured_purity: Decimal | None = Field(default=None, gt=0, le=1)
    margin_pct: Decimal | None = Field(default=None, ge=-50, le=50)
    exchange_rate_mode: Literal[
        "OFFICIAL_BCB", "MANUAL_TENANT", "CUSTOM_COMPANY", "REFERENTIAL"
    ] | None = None
    notes: str | None = Field(default=None, max_length=500)


class CommercialCalculationOut(BaseModel):
    """Resultado detallado de calculadora / simulador."""

    quote_id: UUID
    spot_oz_usd: Decimal
    operation_side: Literal["BUY", "SELL"]
    city_context: CityContextLiteral
    weight_grams: Decimal
    karat_code: str | None
    purity_factor_used: Decimal
    purity_source: Literal["THEORETICAL", "MEASURED"]
    pure_equivalent_grams: Decimal
    theoretical_gram_bob: Decimal
    theoretical_gram_bob_exact: Decimal
    base_total_bob: Decimal
    margin_pct: Decimal
    total_bob: Decimal
    exchange_rate: ExchangeRateAppliedOut
    is_stale: bool
    freshness_status: Literal["FRESH", "MARKET_CLOSED", "STALE"]
    captured_at_utc: datetime


class SimulationOut(BaseModel):
    """Simulación comercial persistida e inmutable."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_by_user_id: UUID
    operation_side: str
    city_context: str
    weight_grams: Decimal
    karat_code: str | None
    purity_factor_used: Decimal
    purity_source: str
    market_quote_id: UUID
    spot_oz_usd: Decimal
    exchange_rate_type: str
    exchange_rate_used: Decimal
    official_exchange_rate_id: UUID | None
    tenant_exchange_rate_id: UUID | None
    theoretical_gram_bob: Decimal
    pure_equivalent_grams: Decimal
    margin_pct: Decimal
    total_bob: Decimal
    notes: str | None
    created_at_utc: datetime
