"""Adaptador para el Tipo de Cambio Oficial del Banco Central de Bolivia (BCB)."""

import html
import re
from datetime import date
from decimal import Decimal, InvalidOperation

import httpx

from app.integrations.providers.base import (
    OfficialRateSnapshot,
    ProviderError,
    ProviderResponseInvalidError,
)

_SPANISH_MONTHS: dict[str, int] = {
    "enero": 1,
    "febrero": 2,
    "marzo": 3,
    "abril": 4,
    "mayo": 5,
    "junio": 6,
    "julio": 7,
    "agosto": 8,
    "septiembre": 9,
    "setiembre": 9,
    "octubre": 10,
    "noviembre": 11,
    "diciembre": 12,
}


def parse_bcb_ultimo_html(raw_html: str) -> OfficialRateSnapshot:
    """Extrae fecha, número de tabla y TCO USD/BOB desde el HTML oficial del BCB."""
    text = html.unescape(re.sub(r"<[^>]+>", " ", raw_html))
    text = re.sub(r"\s+", " ", text).strip()

    date_match = re.search(
        r"FECHA DE LA COTIZACI[ÓO]N:\s*(\d{1,2})\s+de\s+([A-Za-záéíóúÁÉÍÓÚ]+)\s+(\d{4})",
        text,
        re.IGNORECASE,
    )
    if not date_match:
        raise ProviderResponseInvalidError("No se encontró la fecha de cotización en HTML del BCB")

    day = int(date_match.group(1))
    month_name = date_match.group(2).lower()
    year = int(date_match.group(3))
    month = _SPANISH_MONTHS.get(month_name)
    if month is None:
        raise ProviderResponseInvalidError(f"Mes desconocido en HTML del BCB: {month_name!r}")
    effective_date = date(year, month, day)

    table_match = re.search(r"TABLA\s+No\.\s*([0-9A-Za-z-]+)", text, re.IGNORECASE)
    table_number = table_match.group(1) if table_match else None

    usd_match = re.search(
        r"ESTADOS UNIDOS\s+D[ÓO]LAR\s+USD\s+(\d+(?:[.,]\d+)?)",
        text,
        re.IGNORECASE,
    )
    if not usd_match:
        raise ProviderResponseInvalidError("No se encontró la fila USD en HTML del BCB")

    raw_rate = usd_match.group(1).replace(",", ".")
    try:
        rate = Decimal(raw_rate)
    except (InvalidOperation, ValueError) as exc:
        raise ProviderResponseInvalidError(f"Tasa BCB inválida: {raw_rate!r}") from exc

    if rate <= 0 or rate > Decimal("100"):
        raise ProviderResponseInvalidError(f"Tasa BCB fuera de rango razonable: {rate}")

    return OfficialRateSnapshot(
        source_code="BCB",
        currency_pair="USD_BOB",
        effective_date=effective_date,
        official_rate=rate,
        buy_rate=None,
        sell_rate=None,
        table_number=table_number,
        ingestion_method="BCB_AUTO",
    )


class BcbExchangeRateAdapter:
    """Cliente HTTPX para `https://www.bcb.gob.bo/librerias/indicadores/otras/ultimo.php`."""

    source_code = "BCB"

    def __init__(
        self,
        *,
        base_url: str = "https://www.bcb.gob.bo",
        timeout_seconds: float = 15.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout = httpx.Timeout(timeout_seconds, connect=min(5.0, timeout_seconds))
        self._transport = transport

    def fetch_latest_usd_bob(self) -> OfficialRateSnapshot:
        url = f"{self._base_url}/librerias/indicadores/otras/ultimo.php"
        try:
            with httpx.Client(timeout=self._timeout, transport=self._transport) as client:
                response = client.get(url)
        except httpx.TimeoutException as exc:
            raise ProviderError(f"Timeout consultando BCB: {exc}", retryable=True) from exc
        except httpx.HTTPError as exc:
            raise ProviderError(f"Error de red consultando BCB: {exc}", retryable=True) from exc

        if response.status_code >= 500:
            raise ProviderError(
                f"BCB devolvió HTTP {response.status_code}",
                http_status=response.status_code,
                retryable=True,
            )
        if response.status_code != 200:
            raise ProviderError(
                f"BCB devolvió HTTP {response.status_code}",
                http_status=response.status_code,
                retryable=False,
            )

        return parse_bcb_ultimo_html(response.text)
