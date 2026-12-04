"""Pruebas de integración de evaluación multi-tenant de alertas, RLS y RBAC."""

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
from app.services.alert_service import AlertService
from app.services.exchange_rate_service import ExchangeRateService
from app.services.quote_ingestion_service import QuoteIngestionService


def test_alerts_evaluation_per_tenant_rls_isolation_and_read_ack(
    api_client: TestClient,
    pg_test_db: dict[str, str],
) -> None:
    owner_engine = create_engine(pg_test_db["migration_url"])
    try:
        with owner_engine.begin() as conn:
            conn.execute(text("TRUNCATE TABLE market_quotes, market_quote_fetches CASCADE;"))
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

    t_now = datetime(2026, 12, 4, 18, 0, 0, tzinfo=UTC)
    QuoteIngestionService(
        provider=GoldApiComAdapter(
            transport=httpx.MockTransport(
                lambda _r: httpx.Response(
                    200,
                    json={
                        "symbol": "XAU",
                        "currency": "USD",
                        "price": 3746.27,
                        "updatedAt": "2026-12-04T18:00:00Z",
                    },
                )
            )
        ),
        settings=Settings(gold_quote_provider="goldapi_com"),
        sleep_fn=lambda _s: None,
    ).ingest_once(now_utc=t_now)

    # Crear Empresa A (con tasa 13.50 -> ~1625 BOB/g) y Empresa B (oficial 12.03 -> ~1449 BOB/g)
    owner_a = f"ownera_{uuid4().hex[:6]}@lapaz.bo"
    owner_b = f"ownerb_{uuid4().hex[:6]}@apolo.bo"
    for slug, city, email in (
        (f"lapaz-{uuid4().hex[:6]}", "La Paz", owner_a),
        (f"apolo-{uuid4().hex[:6]}", "Apolo", owner_b),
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

    rate_a = api_client.post(
        "/api/v1/pricing/exchange-rates",
        headers=headers_a,
        json={
            "rate_type": "CUSTOM_COMPANY",
            "label": "Mesa La Paz",
            "rate_bob_per_usd": "13.50",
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

    # Ambas empresas crean una regla >= 1500 BOB/g
    r_a = api_client.post(
        "/api/v1/alerts/rules",
        headers=headers_a,
        json={
            "name": "Gramo >= 1500 BOB",
            "rule_type": "UPPER_THRESHOLD",
            "metric_unit": "BOB_GRAM",
            "threshold_value": "1500",
            "hysteresis_value": "20",
            "cooldown_minutes": 60,
        },
    )
    assert r_a.status_code == 201
    r_b = api_client.post(
        "/api/v1/alerts/rules",
        headers=headers_b,
        json={
            "name": "Gramo >= 1500 BOB",
            "rule_type": "UPPER_THRESHOLD",
            "metric_unit": "BOB_GRAM",
            "threshold_value": "1500",
            "hysteresis_value": "20",
            "cooldown_minutes": 60,
        },
    )
    assert r_b.status_code == 201

    # Evaluar en worker: solo Empresa A supera 1500 BOB/g (1625 vs 1449)
    fired_1 = AlertService().evaluate_all_tenants(now_utc=t_now)
    assert fired_1 == 1

    # Segunda evaluación inmediata: 0 duplicados
    fired_2 = AlertService().evaluate_all_tenants(now_utc=t_now)
    assert fired_2 == 0

    events_a = api_client.get("/api/v1/alerts/events", headers=headers_a).json()
    events_b = api_client.get("/api/v1/alerts/events", headers=headers_b).json()
    assert len(events_a) == 1
    assert len(events_b) == 0

    event_a_id = events_a[0]["id"]

    # Aislamiento RLS: Empresa B no puede marcar como leído un evento de Empresa A
    cross_read = api_client.post(
        f"/api/v1/alerts/events/{event_a_id}/read",
        headers=headers_b,
    )
    assert cross_read.status_code == 404

    # Empresa A marca como leído su evento
    ack = api_client.post(
        f"/api/v1/alerts/events/{event_a_id}/read",
        headers=headers_a,
    )
    assert ack.status_code == 200
    assert ack.json()["is_read"] is True
    assert ack.json()["read_at_utc"] is not None

    # RBAC: VIEWER en A no puede crear reglas
    viewer_email = f"viewer_{uuid4().hex[:6]}@lapaz.bo"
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
    assert (
        api_client.post(
            "/api/v1/alerts/rules",
            headers={"Authorization": f"Bearer {viewer_tok}"},
            json={
                "name": "No permitido",
                "rule_type": "TARGET_PRICE",
                "metric_unit": "USD_OZ",
                "threshold_value": "3900",
            },
        ).status_code
        == 403
    )
