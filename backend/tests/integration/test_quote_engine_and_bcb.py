"""Pruebas de integración del motor de cotizaciones, BCB, idempotencia y resiliencia."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import httpx
import psycopg
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.db.session import open_global_session
from app.integrations.providers.bcb import BcbExchangeRateAdapter
from app.integrations.providers.goldapi_com import GoldApiComAdapter
from app.models.global_models import User
from app.repositories.market_quote_repository import MarketQuoteRepository
from app.security.passwords import hash_password
from app.services.exchange_rate_service import ExchangeRateService
from app.services.quote_ingestion_service import (
    _GOLD_INGESTION_LOCK_ID,
    QuoteIngestionService,
)


def _make_gold_service(
    price_seq: list[tuple[int, dict | str]],
    *,
    calls_counter: list[int],
) -> QuoteIngestionService:
    def _handler(_request: httpx.Request) -> httpx.Response:
        calls_counter[0] += 1
        idx = min(calls_counter[0] - 1, len(price_seq) - 1)
        status_code, body = price_seq[idx]
        if isinstance(body, dict):
            return httpx.Response(status_code, json=body)
        return httpx.Response(status_code, text=body)

    adapter = GoldApiComAdapter(transport=httpx.MockTransport(_handler))
    settings = Settings(
        gold_quote_provider="goldapi_com",
        gold_circuit_breaker_threshold=3,
        gold_circuit_breaker_cooldown_seconds=900,
    )
    return QuoteIngestionService(
        provider=adapter,
        settings=settings,
        sleep_fn=lambda _sec: None,
    )


def test_ingestion_idempotency_unchanged_change_circuit_breaker_and_lock(
    pg_test_db: dict[str, str],
) -> None:
    from sqlalchemy import create_engine, text

    owner_engine = create_engine(pg_test_db["migration_url"])
    try:
        with owner_engine.begin() as conn:
            conn.execute(text("TRUNCATE TABLE market_quotes, market_quote_fetches CASCADE;"))
    finally:
        owner_engine.dispose()

    calls = [0]
    t0 = datetime(2026, 12, 4, 16, 4, 0, tzinfo=UTC)
    service = _make_gold_service(
        [
            (
                200,
                {
                    "symbol": "XAU",
                    "currency": "USD",
                    "price": 3746.27,
                    "updatedAt": "2026-12-04T16:03:50Z",
                },
            ),
            # Mismo precio en la siguiente ventana de 15 min -> SUCCESS_UNCHANGED
            (
                200,
                {
                    "symbol": "XAU",
                    "currency": "USD",
                    "price": 3746.27,
                    "updatedAt": "2026-12-04T16:18:50Z",
                },
            ),
            # Precio nuevo en la tercera ventana -> SUCCESS_NEW con variación calculada
            (
                200,
                {
                    "symbol": "XAU",
                    "currency": "USD",
                    "price": 3783.7327,
                    "updatedAt": "2026-12-04T16:33:50Z",
                },
            ),
        ],
        calls_counter=calls,
    )

    # 1. Primera captura en ventana 16:00 -> SUCCESS_NEW
    r1 = service.ingest_once(now_utc=t0)
    assert r1.status == "SUCCESS_NEW"
    assert r1.price_oz_usd == Decimal("3746.27")
    assert calls[0] == 1

    # 2. Misma ventana (16:10) -> idempotente, sin llamada HTTP externa
    r1_dup = service.ingest_once(now_utc=t0 + timedelta(minutes=6))
    assert r1_dup.status == "ALREADY_INGESTED_BUCKET"
    assert calls[0] == 1

    # 3. Siguiente ventana (16:18) con precio idéntico -> SUCCESS_UNCHANGED
    r2 = service.ingest_once(now_utc=t0 + timedelta(minutes=15))
    assert r2.status == "SUCCESS_UNCHANGED"
    assert calls[0] == 2

    # 4. Tercera ventana (16:33) con precio mayor -> variación calculada internamente
    r3 = service.ingest_once(now_utc=t0 + timedelta(minutes=30))
    assert r3.status == "SUCCESS_NEW"
    assert calls[0] == 3

    with open_global_session() as session:
        latest = MarketQuoteRepository().get_latest_quote(session)
        assert latest is not None
        assert latest.price_oz_usd == Decimal("3783.732700")
        assert latest.change_abs_usd == Decimal("37.462700")
        assert latest.change_pct == Decimal("1.0000")
        assert latest.change_source == "COMPUTED_INTERNAL"

    # 5. Bloqueo distribuido pg_try_advisory_xact_lock en otra conexión
    app_dsn = pg_test_db["app_url"].replace("postgresql+psycopg://", "postgresql://")
    with psycopg.connect(app_dsn) as locker_conn:
        with locker_conn.cursor() as cur:
            cur.execute("BEGIN;")
            cur.execute("SELECT pg_advisory_xact_lock(%s);", (_GOLD_INGESTION_LOCK_ID,))
            r_locked = service.ingest_once(now_utc=t0 + timedelta(minutes=45))
            assert r_locked.status == "LOCKED_BY_OTHER"
            cur.execute("ROLLBACK;")

    # 6. Circuit breaker tras 3 fallos HTTP 500 consecutivos y conservación de última cotización
    fail_calls = [0]
    failing_service = _make_gold_service(
        [(500, "Server error")],
        calls_counter=fail_calls,
    )
    for step in (45, 60, 75):
        res_fail = failing_service.ingest_once(now_utc=t0 + timedelta(minutes=step))
        assert res_fail.status == "FAILED"

    calls_before_cb = fail_calls[0]
    res_cb = failing_service.ingest_once(now_utc=t0 + timedelta(minutes=90))
    assert res_cb.status == "CIRCUIT_OPEN"
    assert fail_calls[0] == calls_before_cb  # No llamó al proveedor externo

    # Última cotización válida intacta
    with open_global_session() as session:
        latest_after_fail = MarketQuoteRepository().get_latest_quote(session)
        assert latest_after_fail is not None
        assert latest_after_fail.price_oz_usd == Decimal("3783.732700")


def test_bcb_sync_manual_override_precedence_and_api_endpoints(
    api_client: TestClient,
    pg_test_db: dict[str, str],
) -> None:
    from sqlalchemy import create_engine, text

    owner_engine = create_engine(pg_test_db["migration_url"])
    try:
        with owner_engine.begin() as conn:
            conn.execute(
                text(
                    "TRUNCATE TABLE market_quotes, market_quote_fetches, "
                    "official_exchange_rates CASCADE;"
                )
            )
    finally:
        owner_engine.dispose()

    admin_email = f"padmin_{uuid4().hex[:6]}@apolodigital.bo"
    with open_global_session() as session:
        session.add(
            User(
                email=admin_email,
                password_hash=hash_password("AdminPass!2026"),
                full_name="Platform Admin",
                is_active=True,
                is_platform_admin=True,
            )
        )

    admin_tok = api_client.post(
        "/api/v1/auth/login",
        json={"email": admin_email, "password": "AdminPass!2026"},
    ).json()["access_token"]
    admin_headers = {"Authorization": f"Bearer {admin_tok}"}

    # Crear tenant y usuario ANALYST
    owner_email = f"owner_{uuid4().hex[:6]}@orolapaz.bo"
    t_resp = api_client.post(
        "/api/v1/tenants",
        headers=admin_headers,
        json={
            "slug": f"orolapaz-{uuid4().hex[:6]}",
            "legal_name": "Oro La Paz SRL",
            "commercial_name": "Oro La Paz",
            "city_focus": "La Paz",
            "owner_email": owner_email,
            "owner_full_name": "Owner La Paz",
            "owner_password": "OwnerPass!2026",
        },
    )
    assert t_resp.status_code == 201
    owner_tok = api_client.post(
        "/api/v1/auth/login",
        json={"email": owner_email, "password": "OwnerPass!2026"},
    ).json()["access_token"]
    owner_headers = {"Authorization": f"Bearer {owner_tok}"}

    # Sincronizar BCB_AUTO
    html_sample = (
        "FECHA DE LA COTIZACIÓN: 4 de Diciembre 2026 TABLA No. 228-26 "
        "ESTADOS UNIDOS DÓLAR USD 12.05"
    )
    bcb_service = ExchangeRateService(
        provider=BcbExchangeRateAdapter(
            transport=httpx.MockTransport(lambda _r: httpx.Response(200, text=html_sample))
        )
    )
    auto_rate = bcb_service.sync_from_bcb()
    assert auto_rate.official_rate == Decimal("12.050000")
    assert auto_rate.ingestion_method == "BCB_AUTO"

    # Usuario de tenant NO puede sobrescribir tasa oficial manual -> 403
    forbidden = api_client.post(
        "/api/v1/exchange-rates/official/manual",
        headers=owner_headers,
        json={"effective_date": "2026-12-04", "official_rate": "12.20"},
    )
    assert forbidden.status_code == 403

    # Admin de plataforma registra MANUAL_OVERRIDE
    manual_resp = api_client.post(
        "/api/v1/exchange-rates/official/manual",
        headers=admin_headers,
        json={"effective_date": "2026-12-04", "official_rate": "12.20", "table_number": "MAN-01"},
    )
    assert manual_resp.status_code == 200
    assert manual_resp.json()["ingestion_method"] == "MANUAL_OVERRIDE"
    assert Decimal(manual_resp.json()["official_rate"]) == Decimal("12.20")

    # Nueva ejecución BCB_AUTO en la misma fecha NO sobrescribe MANUAL_OVERRIDE
    after_auto = bcb_service.sync_from_bcb()
    assert after_auto.ingestion_method == "MANUAL_OVERRIDE"
    assert after_auto.official_rate == Decimal("12.200000")

    # Tenant autenticado consulta tasa oficial y cotización vigente (si ya hay quote en DB)
    off_latest = api_client.get("/api/v1/exchange-rates/official/latest", headers=owner_headers)
    assert off_latest.status_code == 200
    assert Decimal(off_latest.json()["official_rate"]) == Decimal("12.20")

    # Ingestar una cotización para probar /quotes/latest y /quotes/history
    calls = [0]
    _make_gold_service(
        [
            (
                200,
                {
                    "symbol": "XAU",
                    "currency": "USD",
                    "price": 3750.0,
                    "updatedAt": "2026-12-04T17:00:00Z",
                },
            )
        ],
        calls_counter=calls,
    ).ingest_once(now_utc=datetime(2026, 12, 4, 17, 1, 0, tzinfo=UTC))

    q_latest = api_client.get("/api/v1/quotes/latest", headers=owner_headers)
    assert q_latest.status_code == 200
    assert Decimal(q_latest.json()["quote"]["price_oz_usd"]) == Decimal("3750.0")

    q_hist = api_client.get("/api/v1/quotes/history", headers=owner_headers)
    assert q_hist.status_code == 200
    assert len(q_hist.json()) >= 1
    assert date.fromisoformat(off_latest.json()["effective_date"]) == date(2026, 12, 4)
