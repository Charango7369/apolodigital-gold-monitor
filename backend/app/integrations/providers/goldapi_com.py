"""Adaptador desacoplado para Gold-API.com (Opción B — proveedor principal)."""

import time
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

import httpx

from app.integrations.providers.base import (
    ProviderError,
    ProviderRateLimitError,
    ProviderResponseInvalidError,
    QuoteSnapshot,
)


def _parse_positive_decimal(raw_value: Any, field_name: str) -> Decimal:
    if raw_value is None or isinstance(raw_value, bool):
        raise ProviderResponseInvalidError(f"Campo '{field_name}' ausente o inválido")
    try:
        value = Decimal(str(raw_value))
    except (InvalidOperation, ValueError) as exc:
        raise ProviderResponseInvalidError(
            f"Campo '{field_name}' no es numérico válido: {raw_value}"
        ) from exc
    if value <= 0:
        raise ProviderResponseInvalidError(f"Campo '{field_name}' debe ser positivo: {value}")
    return value


def _parse_iso_utc(raw_ts: Any) -> datetime | None:
    if not raw_ts or not isinstance(raw_ts, str):
        return None
    normalized = raw_ts.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


class GoldApiComAdapter:
    """Cliente HTTPX para `GET https://api.gold-api.com/price/XAU`."""

    provider_code = "goldapi_com"

    def __init__(
        self,
        *,
        base_url: str = "https://api.gold-api.com",
        timeout_seconds: float = 10.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout = httpx.Timeout(timeout_seconds, connect=min(5.0, timeout_seconds))
        self._transport = transport

    def fetch_spot_xau_usd(self) -> QuoteSnapshot:
        url = f"{self._base_url}/price/XAU"
        started = time.monotonic()
        try:
            with httpx.Client(timeout=self._timeout, transport=self._transport) as client:
                response = client.get(url, headers={"Accept": "application/json"})
        except httpx.TimeoutException as exc:
            raise ProviderError(
                f"Timeout consultando Gold-API.com: {exc}", retryable=True
            ) from exc
        except httpx.HTTPError as exc:
            raise ProviderError(
                f"Error de red consultando Gold-API.com: {exc}", retryable=True
            ) from exc

        latency_ms = int((time.monotonic() - started) * 1000)

        if response.status_code == 429:
            raise ProviderRateLimitError("Gold-API.com devolvió HTTP 429")
        if response.status_code >= 500:
            raise ProviderError(
                f"Gold-API.com devolvió HTTP {response.status_code}",
                http_status=response.status_code,
                retryable=True,
            )
        if response.status_code != 200:
            raise ProviderError(
                f"Gold-API.com devolvió HTTP {response.status_code}",
                http_status=response.status_code,
                retryable=False,
            )

        try:
            payload = response.json()
        except ValueError as exc:
            raise ProviderResponseInvalidError(
                "Respuesta de Gold-API.com no es JSON válido",
                http_status=response.status_code,
            ) from exc

        if not isinstance(payload, dict):
            raise ProviderResponseInvalidError(
                "Payload de Gold-API.com debe ser un objeto JSON",
                http_status=response.status_code,
            )

        symbol = str(payload.get("symbol", "")).upper()
        currency = str(payload.get("currency", "")).upper()
        if symbol != "XAU" or currency != "USD":
            raise ProviderResponseInvalidError(
                f"Símbolo o moneda inesperados: symbol={symbol!r}, currency={currency!r}",
                http_status=response.status_code,
            )

        price = _parse_positive_decimal(payload.get("price"), "price")
        provider_ts = _parse_iso_utc(payload.get("updatedAt"))

        return QuoteSnapshot(
            provider_code=self.provider_code,
            symbol="XAUUSD",
            currency="USD",
            price_oz_usd=price,
            bid_oz_usd=None,
            ask_oz_usd=None,
            high_oz_usd=None,
            low_oz_usd=None,
            provider_timestamp_utc=provider_ts,
            http_status=response.status_code,
            latency_ms=latency_ms,
            raw_payload=payload,
        )
