"""Pruebas unitarias de adaptadores desacoplados, buckets UTC y detección de obsolescencia."""

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import httpx
import pytest

from app.integrations.providers.base import (
    ProviderError,
    ProviderRateLimitError,
    ProviderResponseInvalidError,
)
from app.integrations.providers.bcb import BcbExchangeRateAdapter
from app.integrations.providers.goldapi_com import GoldApiComAdapter
from app.integrations.providers.goldapi_net import GoldApiNetAdapter
from app.services.quote_ingestion_service import normalize_bucket_utc
from app.services.staleness import evaluate_quote_freshness

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures"


def test_goldapi_com_adapter_parses_real_fixture() -> None:
    raw = (FIXTURES_DIR / "goldapi_com_xau_usd.json").read_text(encoding="utf-8")
    transport = httpx.MockTransport(
        lambda request: httpx.Response(200, text=raw, headers={"Content-Type": "application/json"})
    )
    adapter = GoldApiComAdapter(transport=transport)
    snap = adapter.fetch_spot_xau_usd()

    assert snap.provider_code == "goldapi_com"
    assert snap.symbol == "XAUUSD"
    assert snap.currency == "USD"
    assert snap.price_oz_usd == Decimal("3746.27002")
    assert snap.bid_oz_usd is None
    assert snap.ask_oz_usd is None
    assert snap.provider_timestamp_utc == datetime(2026, 12, 4, 16, 19, 45, tzinfo=UTC)


def test_goldapi_com_adapter_handles_errors_and_invalid_payload() -> None:
    t429 = httpx.MockTransport(lambda req: httpx.Response(429, text="Too many"))
    with pytest.raises(ProviderRateLimitError):
        GoldApiComAdapter(transport=t429).fetch_spot_xau_usd()

    t500 = httpx.MockTransport(lambda req: httpx.Response(503, text="Down"))
    with pytest.raises(ProviderError) as exc_info:
        GoldApiComAdapter(transport=t500).fetch_spot_xau_usd()
    assert exc_info.value.retryable is True

    t_bad = httpx.MockTransport(
        lambda req: httpx.Response(200, json={"symbol": "XAU", "currency": "USD", "price": -5})
    )
    with pytest.raises(ProviderResponseInvalidError):
        GoldApiComAdapter(transport=t_bad).fetch_spot_xau_usd()


def test_goldapi_net_adapter_parses_fase0_fixture() -> None:
    raw = (FIXTURES_DIR / "goldapi_net_xau_usd.json").read_text(encoding="utf-8")
    captured_headers: dict[str, str] = {}

    def _handler(request: httpx.Request) -> httpx.Response:
        captured_headers.update(dict(request.headers))
        return httpx.Response(
            200,
            text=raw,
            headers={"Date": "Thu, 03 Dec 2026 11:39:59 GMT"},
        )

    adapter = GoldApiNetAdapter(api_key="test-key", transport=httpx.MockTransport(_handler))
    snap = adapter.fetch_spot_xau_usd()

    assert captured_headers.get("x-api-key") == "test-key"
    assert snap.price_oz_usd == Decimal("3724.855")
    assert snap.bid_oz_usd == Decimal("3724.78")
    assert snap.ask_oz_usd == Decimal("3724.93")


def test_bcb_adapter_parses_sample_html() -> None:
    raw_html = (FIXTURES_DIR / "bcb_ultimo_sample.html").read_text(encoding="utf-8")
    transport = httpx.MockTransport(lambda req: httpx.Response(200, text=raw_html))
    snap = BcbExchangeRateAdapter(transport=transport).fetch_latest_usd_bob()

    assert snap.source_code == "BCB"
    assert snap.effective_date == date(2026, 12, 3)
    assert snap.official_rate == Decimal("12.03")
    assert snap.table_number == "227-26"


def test_normalize_bucket_utc() -> None:
    dt = datetime(2026, 12, 4, 16, 29, 59, tzinfo=UTC)
    assert normalize_bucket_utc(dt, 15) == datetime(2026, 12, 4, 16, 15, 0, tzinfo=UTC)
    dt2 = datetime(2026, 12, 4, 16, 45, 0, tzinfo=UTC)
    assert normalize_bucket_utc(dt2, 15) == datetime(2026, 12, 4, 16, 45, 0, tzinfo=UTC)


def test_staleness_weekday_and_weekend_window() -> None:
    # Viernes 14:10 UTC con captura 14:00 UTC -> FRESH
    captured_fri = datetime(2026, 12, 4, 14, 0, 0, tzinfo=UTC)
    now_fresh = datetime(2026, 12, 4, 14, 10, 0, tzinfo=UTC)
    ev_fresh = evaluate_quote_freshness(captured_at_utc=captured_fri, now_utc=now_fresh)
    assert ev_fresh.is_stale is False
    assert ev_fresh.freshness_status == "FRESH"

    # Viernes 15:00 UTC con captura 14:00 UTC -> STALE
    now_stale = datetime(2026, 12, 4, 15, 0, 0, tzinfo=UTC)
    ev_stale = evaluate_quote_freshness(captured_at_utc=captured_fri, now_utc=now_stale)
    assert ev_stale.is_stale is True
    assert ev_stale.freshness_status == "STALE"

    # Fin de semana (Sábado 15:00 UTC) con cierre de Viernes 21:45 UTC -> MARKET_CLOSED, no STALE
    friday_close = datetime(2026, 12, 4, 21, 45, 0, tzinfo=UTC)
    saturday = datetime(2026, 12, 5, 15, 0, 0, tzinfo=UTC)
    ev_weekend = evaluate_quote_freshness(captured_at_utc=friday_close, now_utc=saturday)
    assert ev_weekend.is_stale is False
    assert ev_weekend.market_status == "WEEKEND_CLOSED"
    assert ev_weekend.freshness_status == "MARKET_CLOSED"
