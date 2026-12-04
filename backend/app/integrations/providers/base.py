"""Contratos desacoplados y excepciones para proveedores externos."""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Protocol


class ProviderError(Exception):
    """Error genérico de comunicación o contrato con proveedor externo."""

    def __init__(
        self,
        message: str,
        *,
        http_status: int | None = None,
        retryable: bool = True,
    ) -> None:
        self.message = message
        self.http_status = http_status
        self.retryable = retryable
        super().__init__(message)


class ProviderRateLimitError(ProviderError):
    """El proveedor respondió HTTP 429 Too Many Requests."""

    def __init__(self, message: str = "Límite de peticiones excedido en proveedor") -> None:
        super().__init__(message, http_status=429, retryable=False)


class ProviderResponseInvalidError(ProviderError):
    """La respuesta del proveedor no cumple el contrato esperado."""

    def __init__(self, message: str, *, http_status: int | None = None) -> None:
        super().__init__(message, http_status=http_status, retryable=False)


@dataclass(frozen=True, slots=True)
class QuoteSnapshot:
    """Cotización internacional normalizada XAU/USD en Decimal exacto."""

    provider_code: str
    symbol: str
    currency: str
    price_oz_usd: Decimal
    bid_oz_usd: Decimal | None
    ask_oz_usd: Decimal | None
    high_oz_usd: Decimal | None
    low_oz_usd: Decimal | None
    provider_timestamp_utc: datetime | None
    http_status: int
    latency_ms: int
    raw_payload: dict[str, Any]


@dataclass(frozen=True, slots=True)
class OfficialRateSnapshot:
    """Tipo de cambio oficial normalizado USD/BOB en Decimal exacto."""

    source_code: str
    currency_pair: str
    effective_date: date
    official_rate: Decimal
    buy_rate: Decimal | None
    sell_rate: Decimal | None
    table_number: str | None
    ingestion_method: str = "BCB_AUTO"


class GoldQuoteProvider(Protocol):
    """Interfaz desacoplada para proveedores de cotización internacional de oro."""

    provider_code: str

    def fetch_spot_xau_usd(self) -> QuoteSnapshot:
        """Consulta el precio spot actual de XAU/USD."""
        ...


class OfficialExchangeRateProvider(Protocol):
    """Interfaz desacoplada para fuentes oficiales de tipo de cambio USD/BOB."""

    source_code: str

    def fetch_latest_usd_bob(self) -> OfficialRateSnapshot:
        """Obtiene el último tipo de cambio oficial publicado."""
        ...
