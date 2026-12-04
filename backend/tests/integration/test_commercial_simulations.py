"""Pruebas de integración de simulador comercial, inmutabilidad, RLS y exportación CSV."""

from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

import httpx
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.core.config import Settings
from app.db.session import open_global_session
from app.integrations.providers.goldapi_com import GoldApiComAdapter
from app.models.global_models import User
from app.security.passwords import hash_password
from app.services.exchange_rate_service import ExchangeRateService
from app.services.quote_ingestion_service import QuoteIngestionService


def test_commercial_simulations_immutability_rls_rbac_and_csv(
    api_client: TestClient,
    pg_test_db: dict[str, str],
) -> None:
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

    ExchangeRateService().set_manual_override(
        effective_date=datetime(2026, 12, 4, tzinfo=UTC).date(),
        official_rate=Decimal("12.03"),
        table_number="227-26",
    )
    QuoteIngestionService(
        provider=GoldApiComAdapter(
            transport=httpx.MockTransport(
                lambda _r: httpx.Response(
                    200,
                    json={
                        "symbol": "XAU",
                        "currency": "USD",
                        "price": 3724.855,
                        "updatedAt": "2026-12-04T19:00:00Z",
                    },
                )
            )
        ),
        settings=Settings(gold_quote_provider="goldapi_com"),
        sleep_fn=lambda _s: None,
    ).ingest_once(now_utc=datetime(2026, 12, 4, 19, 0, 0, tzinfo=UTC))

    owner_a = f"ownera_{uuid4().hex[:6]}@apolo.bo"
    owner_b = f"ownerb_{uuid4().hex[:6]}@lapaz.bo"
    for slug, city, email in (
        (f"apolo-{uuid4().hex[:6]}", "Apolo", owner_a),
        (f"lapaz-{uuid4().hex[:6]}", "La Paz", owner_b),
    ):
        api_client.post(
            "/api/v1/tenants",
            headers=admin_headers,
            json={
                "slug": slug,
                "legal_name": f"Oro {city} SRL",
                "commercial_name": f"Oro {city}",
                "city_focus": city,
                "owner_email": email,
                "owner_full_name": f"Dueño {city}",
                "owner_password": "Password!2026",
            },
        )

    tok_a = api_client.post(
        "/api/v1/auth/login", json={"email": owner_a, "password": "Password!2026"}
    ).json()["access_token"]
    headers_a = {"Authorization": f"Bearer {tok_a}"}

    tok_b = api_client.post(
        "/api/v1/auth/login", json={"email": owner_b, "password": "Password!2026"}
    ).json()["access_token"]
    headers_b = {"Authorization": f"Bearer {tok_b}"}

    # 1. Cálculo previo sin persistencia
    calc_resp = api_client.post(
        "/api/v1/commercial/calculate",
        headers=headers_a,
        json={
            "operation_side": "BUY",
            "city_context": "APOLO",
            "weight_grams": "10",
            "karat_code": "18K",
            "measured_purity": "0.8950",
            "margin_pct": "2.0",
        },
    )
    assert calc_resp.status_code == 200
    assert Decimal(calc_resp.json()["pure_equivalent_grams"]) == Decimal("8.950000")

    # 2. Guardar simulación con nota potencialmente maliciosa para CSV
    sim_resp = api_client.post(
        "/api/v1/commercial/simulations",
        headers=headers_a,
        json={
            "operation_side": "BUY",
            "city_context": "APOLO",
            "weight_grams": "10",
            "karat_code": "18K",
            "measured_purity": "0.8950",
            "margin_pct": "2.0",
            "notes": "=SUM(A1:A2)",
        },
    )
    assert sim_resp.status_code == 201
    saved_total = Decimal(sim_resp.json()["total_bob"])

    # 3. Cambiar la tasa de Empresa A a 14.00 -> la simulación guardada NO cambia
    rate_a = api_client.post(
        "/api/v1/pricing/exchange-rates",
        headers=headers_a,
        json={
            "rate_type": "CUSTOM_COMPANY",
            "label": "Nueva Mesa",
            "rate_bob_per_usd": "14.00",
            "activate": True,
        },
    ).json()
    api_client.put(
        "/api/v1/pricing/settings",
        headers=headers_a,
        json={
            "default_exchange_rate_mode": "CUSTOM_COMPANY",
            "active_tenant_exchange_rate_id": rate_a["id"],
            "default_margin_buy_pct": "0",
            "default_margin_sell_pct": "0",
            "display_decimals_bob": 2,
        },
    )
    list_a = api_client.get("/api/v1/commercial/simulations", headers=headers_a).json()
    assert len(list_a) == 1
    assert Decimal(list_a[0]["total_bob"]) == saved_total
    assert Decimal(list_a[0]["exchange_rate_used"]) == Decimal("12.03")

    # 4. Aislamiento RLS: Empresa B ve 0 simulaciones de A
    assert api_client.get("/api/v1/commercial/simulations", headers=headers_b).json() == []

    # 5. Exportación CSV con neutralización de fórmula
    csv_resp = api_client.get("/api/v1/commercial/simulations/export.csv", headers=headers_a)
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers["content-type"]
    assert "'=SUM(A1:A2)" in csv_resp.text

    # 6. RBAC: VIEWER puede calcular/listar pero no guardar simulación -> 403
    viewer_email = f"viewer_{uuid4().hex[:6]}@apolo.bo"
    api_client.post(
        "/api/v1/tenant-users",
        headers=headers_a,
        json={
            "email": viewer_email,
            "full_name": "Viewer",
            "password": "ViewerPass!2026",
            "role": "VIEWER",
        },
    )
    viewer_tok = api_client.post(
        "/api/v1/auth/login", json={"email": viewer_email, "password": "ViewerPass!2026"}
    ).json()["access_token"]
    viewer_headers = {"Authorization": f"Bearer {viewer_tok}"}
    assert (
        api_client.post(
            "/api/v1/commercial/calculate",
            headers=viewer_headers,
            json={"operation_side": "BUY", "city_context": "APOLO", "weight_grams": "5"},
        ).status_code
        == 200
    )
    assert (
        api_client.post(
            "/api/v1/commercial/simulations",
            headers=viewer_headers,
            json={"operation_side": "BUY", "city_context": "APOLO", "weight_grams": "5"},
        ).status_code
        == 403
    )

    # 7. Auditoría registrada
    logs_a = api_client.get("/api/v1/audit-logs", headers=headers_a).json()
    assert any(item["action"] == "TENANT_SIMULATION_CREATED" for item in logs_a)
