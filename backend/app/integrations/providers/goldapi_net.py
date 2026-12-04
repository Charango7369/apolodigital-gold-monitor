"""Adaptador secundario desacoplado para GoldAPI.net (contrato verificado en Fase 0)."""

import time
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from email.utils import parsedate_to_datetime
from typing import Any

import httpx

from app.integrations.providers.base import (
    ProviderError,
    ProviderRateLimitError,
    ProviderResponseInvalidError,
    QuoteSnapshot,
)


def _parse_decimal(raw_value: Any, field_name: str, *, required: bool = False) -> Decimal | None:
    if raw_value is None:
        if required:
            raise ProviderResponseInvalidError(f"Campo '{field_name}' ausente")
        return None
    if isinstance(raw_value, bool):
        raise ProviderResponseInvalidError(f"Campo '{field_name}' inválido")
    try:
        value = Decimal(str(raw_value))
    except (InvalidOperation, ValueError) as exc:
        raise ProviderResponseInvalidError(
            f"Campo '{field_name}' no es numérico válido: {raw_value}"
        ) from exc
    if value <= 0:
        raise ProviderResponseInvalidError(f"Campo '{field_name}' debe ser positivo: {value}")
    return value


def _parse_http_date(raw_date: str | None) -> datetime | None:
    if not raw_date:
        return None
    try:
        dt = parsedate_to_datetime(raw_date)
    except (TypeError, ValueError):
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


class GoldApiNetAdapter:
    """Cliente HTTPX para `GET https://app.goldapi.net/api/price/XAU/USD`."""

    provider_code = "goldapi"

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str = "https://app.goldapi.net",
        timeout_seconds: float = 10.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._timeout = httpx.Timeout(timeout_seconds, connect=min(5.0, timeout_seconds))
        self._transport = transport

    def fetch_spot_xau_usd(self) -> QuoteSnapshot:
        if not self._api_key:
            raise ProviderError(
                "GOLDAPI_API_KEY no configurada para proveedor goldapi_net",
                retryable=False,
            )

        url = f"{self._base_url}/api/price/XAU/USD"
        started = time.monotonic()
        try:
            with httpx.Client(timeout=self._timeout, transport=self._transport) as client:
                response = client.get(
                    url,
                    headers={"x-api-key": self._api_key, "Accept": "application/json"},
                )
        except httpx.TimeoutException as exc:
            raise ProviderError(
                f"Timeout consultando GoldAPI.net: {exc}", retryable=True
            ) from exc
        except httpx.HTTPError as exc:
            raise ProviderError(
                f"Error de red consultando GoldAPI.net: {exc}", retryable=True
            ) from exc

        latency_ms = int((time.monotonic() - started) * 1000)

        if response.status_code == 429:
            raise ProviderRateLimitError("GoldAPI.net devolvió HTTP 429")
        if response.status_code >= 500:
            raise ProviderError(
                f"GoldAPI.net devolvió HTTP {response.status_code}",
                http_status=response.status_code,
                retryable=True,
            )
        if response.status_code != 200:
            raise ProviderError(
                f"GoldAPI.net devolvió HTTP {response.status_code}",
                http_status=response.status_code,
                retryable=False,
            )

        try:
            payload = response.json()
        except ValueError as exc:
            raise ProviderResponseInvalidError(
                "Respuesta de GoldAPI.net no es JSON válido",
                http_status=response.status_code,
            ) from exc

        if not isinstance(payload, dict):
            raise ProviderResponseInvalidError(
                "Payload de GoldAPI.net debe ser un objeto JSON",
                http_status=response.status_code,
            )

        price = _parse_decimal(payload.get("price"), "price", required=True)
        assert price is not None

        return QuoteSnapshot(
            provider_code=self.provider_code,
            symbol=str(payload.get("symbol", "XAUUSD")).upper(),
            currency=str(payload.get("currency", "USD")).upper(),
            price_oz_usd=price,
            bid_oz_usd=_parse_decimal(payload.get("bid"), "bid"),
            ask_oz_usd=_parse_decimal(payload.get("ask"), "ask"),
            high_oz_usd=_parse_decimal(payload.get("high"), "high"),
            low_oz_usd=_parse_decimal(payload.get("low"), "low"),
            provider_timestamp_utc=_parse_http_date(response.headers.get("Date")),
            http_status=response.status_code,
            latency_ms=latency_ms,
            raw_payload=payload,
        )
