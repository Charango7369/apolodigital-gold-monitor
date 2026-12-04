"""Esquemas Pydantic para cotizaciones internacionales y tasas oficiales."""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class MarketQuoteOut(BaseModel):
    """Cotización histórica XAU/USD."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    symbol: str
    currency: str
    price_oz_usd: Decimal
    bid_oz_usd: Decimal | None
    ask_oz_usd: Decimal | None
    high_oz_usd: Decimal | None
    low_oz_usd: Decimal | None
    change_abs_usd: Decimal | None
    change_pct: Decimal | None
    change_source: str
    provider_http_date_utc: datetime | None
    captured_at_utc: datetime


class LatestQuoteResponse(BaseModel):
    """Cotización vigente con metadatos explícitos de frescura y mercado."""

    quote: MarketQuoteOut
    age_seconds: int
    is_stale: bool
    market_status: Literal["OPEN", "WEEKEND_CLOSED"]
    freshness_status: Literal["FRESH", "MARKET_CLOSED", "STALE"]


class IngestionRunResponse(BaseModel):
    """Resultado de ejecución manual/programada de ingesta."""

    status: str
    bucket_utc: datetime
    provider_code: str
    quote_id: UUID | None = None
    price_oz_usd: Decimal | None = None
    detail: str | None = None


class OfficialExchangeRateOut(BaseModel):
    """Tipo de cambio oficial USD/BOB."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source_code: str
    currency_pair: str
    effective_date: date
    official_rate: Decimal
    buy_rate: Decimal | None
    sell_rate: Decimal | None
    table_number: str | None
    ingestion_method: str
    captured_at_utc: datetime


class ManualOfficialRateRequest(BaseModel):
    """Carga manual administrada del tipo de cambio oficial USD/BOB."""

    effective_date: date
    official_rate: Decimal = Field(gt=0, le=100)
    table_number: str | None = Field(default=None, max_length=64)
