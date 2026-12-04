"""Pruebas de integración de motor de precios, tasas privadas por empresa y RLS."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import httpx
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.db.session import open_global_session
from app.integrations.providers.goldapi_com import GoldApiComAdapter
from app.models.global_models import User
from app.security.passwords import hash_password
from app.services.exchange_rate_service import ExchangeRateService
from app.services.quote_ingestion_service import QuoteIngestionService


def test_pricing_conversion_tenant_rates_history_stats_and_rls_isolation(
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

    # 1. Crear Platform Admin y sembrar BCB + 2 cotizaciones históricas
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

    # Tasa oficial BCB 12.03
    ExchangeRateService().set_manual_override(
        effective_date=datetime(2026, 11, 20, tzinfo=UTC).date(),
        official_rate=Decimal("12.03"),
        table_number="218-26",
    )

    # 2 cotizaciones XAU/USD
    prices = [3724.855, 3746.27002]
    idx = [0]

    def _handler(_req: httpx.Request) -> httpx.Response:
        p = prices[idx[0]]
        idx[0] += 1
        return httpx.Response(
            200,
            json={
                "symbol": "XAU",
                "currency": "USD",
                "price": p,
                "updatedAt": "2026-11-20T16:19:45Z",
            },
        )

    ingestor = QuoteIngestionService(
        provider=GoldApiComAdapter(transport=httpx.MockTransport(_handler)),
        settings=Settings(gold_quote_provider="goldapi_com"),
        sleep_fn=lambda _s: None,
    )
    t0 = datetime(2026, 11, 20, 16, 0, 0, tzinfo=UTC)
    assert ingestor.ingest_once(now_utc=t0).status == "SUCCESS_NEW"
    assert ingestor.ingest_once(now_utc=t0 + timedelta(minutes=15)).status == "SUCCESS_NEW"

    # 2. Crear Empresa A (La Paz) y Empresa B (Apolo)
    owner_a = f"ownera_{uuid4().hex[:6]}@lapaz.bo"
    owner_b = f"ownerb_{uuid4().hex[:6]}@apolo.bo"
    api_client.post(
        "/api/v1/tenants",
        headers=admin_headers,
        json={
            "slug": f"lapaz-{uuid4().hex[:6]}",
            "legal_name": "Oro La Paz SRL",
            "commercial_name": "Oro La Paz",
            "city_focus": "La Paz",
            "owner_email": owner_a,
            "owner_full_name": "Dueño A",
            "owner_password": "PasswordA!2026",
        },
    )
    api_client.post(
        "/api/v1/tenants",
        headers=admin_headers,
        json={
            "slug": f"apolo-{uuid4().hex[:6]}",
            "legal_name": "Oro Apolo SA",
            "commercial_name": "Oro Apolo",
            "city_focus": "Apolo",
            "owner_email": owner_b,
            "owner_full_name": "Dueño B",
            "owner_password": "PasswordB!2026",
        },
    )

    tok_a = api_client.post(
        "/api/v1/auth/login", json={"email": owner_a, "password": "PasswordA!2026"}
    ).json()["access_token"]
    headers_a = {"Authorization": f"Bearer {tok_a}"}

    tok_b = api_client.post(
        "/api/v1/auth/login", json={"email": owner_b, "password": "PasswordB!2026"}
    ).json()["access_token"]
    headers_b = {"Authorization": f"Bearer {tok_b}"}

    # 3. Empresa A registra tasa personalizada 13.50 y activa CUSTOM_COMPANY
    rate_a_resp = api_client.post(
        "/api/v1/pricing/exchange-rates",
        headers=headers_a,
        json={
            "rate_type": "CUSTOM_COMPANY",
            "label": "Mesa La Paz Efectivo",
            "rate_bob_per_usd": "13.50",
            "spread_pct": "1.25",
            "activate": True,
        },
    )
    assert rate_a_resp.status_code == 201, rate_a_resp.text
    rate_a_id = rate_a_resp.json()["id"]

    upd_a = api_client.put(
        "/api/v1/pricing/settings",
        headers=headers_a,
        json={
            "default_exchange_rate_mode": "CUSTOM_COMPANY",
            "active_tenant_exchange_rate_id": rate_a_id,
            "default_margin_buy_pct": "2.00",
            "default_margin_sell_pct": "1.50",
            "display_decimals_bob": 2,
        },
    )
    assert upd_a.status_code == 200, upd_a.text

    # 4. Consultar precios vigentes en A (13.50) y en B (12.03 oficial BCB)
    cur_a = api_client.get(
        "/api/v1/pricing/current?measured_purity=0.8950", headers=headers_a
    )
    assert cur_a.status_code == 200, cur_a.text
    body_a = cur_a.json()
    assert body_a["exchange_rate"]["rate_type"] == "CUSTOM_COMPANY"
    assert Decimal(body_a["exchange_rate"]["rate_bob_per_usd"]) == Decimal("13.50")
    assert any(k["code"] == "MEASURED" for k in body_a["karat_breakdown"])

    cur_b = api_client.get("/api/v1/pricing/current", headers=headers_b)
    assert cur_b.status_code == 200, cur_b.text
    body_b = cur_b.json()
    assert body_b["exchange_rate"]["rate_type"] == "OFFICIAL_BCB"
    assert Decimal(body_b["exchange_rate"]["rate_bob_per_usd"]) == Decimal("12.03")

    # Empresa B no ve la tasa privada de Empresa A
    rates_b = api_client.get("/api/v1/pricing/exchange-rates", headers=headers_b).json()
    assert len(rates_b["rates"]) == 0

    # 5. Histórico y estadísticas en A
    hist_a = api_client.get("/api/v1/pricing/history?limit=10", headers=headers_a)
    assert hist_a.status_code == 200
    stats = hist_a.json()["statistics"]
    assert stats["sample_count"] == 2
    assert Decimal(stats["min_oz_usd"]) == Decimal("3724.855")
    assert Decimal(stats["max_oz_usd"]) == Decimal("3746.27002")

    # 6. RBAC: VIEWER en Empresa A no puede crear tasa privada
    viewer_email = f"viewer_{uuid4().hex[:6]}@lapaz.bo"
    api_client.post(
        "/api/v1/tenant-users",
        headers=headers_a,
        json={
            "email": viewer_email,
            "full_name": "Viewer A",
            "password": "ViewerPass!2026",
            "role": "VIEWER",
        },
    )
    viewer_tok = api_client.post(
        "/api/v1/auth/login", json={"email": viewer_email, "password": "ViewerPass!2026"}
    ).json()["access_token"]
    assert (
        api_client.post(
            "/api/v1/pricing/exchange-rates",
            headers={"Authorization": f"Bearer {viewer_tok}"},
            json={
                "rate_type": "MANUAL_TENANT",
                "label": "No permitido",
                "rate_bob_per_usd": "14.00",
            },
        ).status_code
        == 403
    )

    # 7. Auditoría registrada en A
    logs_a = api_client.get("/api/v1/audit-logs", headers=headers_a).json()
    actions = {item["action"] for item in logs_a}
    assert "TENANT_EXCHANGE_RATE_CREATED" in actions
    assert "TENANT_PRICING_SETTINGS_UPDATED" in actions
