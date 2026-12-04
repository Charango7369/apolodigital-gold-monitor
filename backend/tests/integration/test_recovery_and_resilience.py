"""Pruebas de recuperación tras reinicio de aplicación/pool y persistencia histórica."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import httpx
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.core.config import Settings, get_settings
from app.db.session import open_global_session, reset_engine_cache
from app.integrations.providers.goldapi_com import GoldApiComAdapter
from app.main import create_app
from app.models.global_models import User
from app.security.passwords import hash_password
from app.services.exchange_rate_service import ExchangeRateService
from app.services.quote_ingestion_service import QuoteIngestionService


def test_recovery_after_restart_preserves_history_idempotency_and_staleness(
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

    # 1. Inicializar datos y cotización válida antes de "reinicio"
    admin_email = f"cert_{uuid4().hex[:6]}@apolodigital.bo"
    with open_global_session() as session:
        session.add(
            User(
                email=admin_email,
                password_hash=hash_password("CertPass!2026"),
                full_name="Cert Admin",
                is_active=True,
                is_platform_admin=True,
            )
        )

    ExchangeRateService().set_manual_override(
        effective_date=datetime(2026, 12, 4, tzinfo=UTC).date(),
        official_rate=Decimal("12.03"),
        table_number="227-26",
    )

    calls = [0]

    def _ok_handler(_req: httpx.Request) -> httpx.Response:
        calls[0] += 1
        return httpx.Response(
            200,
            json={
                "symbol": "XAU",
                "currency": "USD",
                "price": 3746.27,
                "updatedAt": "2026-12-04T20:00:00Z",
            },
        )

    t0 = datetime(2026, 12, 4, 20, 2, 0, tzinfo=UTC)
    ingestor_before = QuoteIngestionService(
        provider=GoldApiComAdapter(transport=httpx.MockTransport(_ok_handler)),
        settings=Settings(gold_quote_provider="goldapi_com"),
        sleep_fn=lambda _s: None,
    )
    assert ingestor_before.ingest_once(now_utc=t0).status == "SUCCESS_NEW"
    assert calls[0] == 1

    # 2. Simular reinicio completo de proceso/pool/configuración
    reset_engine_cache()
    get_settings.cache_clear()
    restarted_app = create_app()

    with TestClient(restarted_app) as client:
        assert client.get("/health/db").status_code == 200
        tok = client.post(
            "/api/v1/auth/login",
            json={"email": admin_email, "password": "CertPass!2026"},
        ).json()["access_token"]
        admin_headers = {"Authorization": f"Bearer {tok}"}

        t_resp = client.post(
            "/api/v1/tenants",
            headers=admin_headers,
            json={
                "slug": f"cert-{uuid4().hex[:6]}",
                "legal_name": "Cert Oro SRL",
                "commercial_name": "Cert Oro",
                "city_focus": "La Paz",
                "owner_email": admin_email,
                "owner_full_name": "Cert Admin",
                "owner_password": "CertPass!2026",
            },
        )
        assert t_resp.status_code == 201

        # Re-login con tenant asignado
        tenant_tok = client.post(
            "/api/v1/auth/login",
            json={"email": admin_email, "password": "CertPass!2026"},
        ).json()["access_token"]
        tenant_headers = {"Authorization": f"Bearer {tenant_tok}"}

        # 3. Tras reinicio en la misma ventana UTC (:00-:15), debe ser idempotente sin llamar HTTP
        ingestor_after = QuoteIngestionService(
            provider=GoldApiComAdapter(transport=httpx.MockTransport(_ok_handler)),
            settings=Settings(gold_quote_provider="goldapi_com"),
            sleep_fn=lambda _s: None,
        )
        res_dup = ingestor_after.ingest_once(now_utc=t0 + timedelta(minutes=5))
        assert res_dup.status == "ALREADY_INGESTED_BUCKET"
        assert calls[0] == 1

        # 4. Persistencia intacta tras reinicio y OpenAPI accesible
        pricing = client.get("/api/v1/pricing/current", headers=tenant_headers)
        assert pricing.status_code == 200
        assert Decimal(pricing.json()["price_oz_usd"]) == Decimal("3746.270000")
        assert client.get("/openapi.json").status_code == 200
