# INFORME DE FASE 2 — Motor de Cotizaciones

## 1. Identificación de fase
**FASE 2 — Motor de cotizaciones** (`ApoloDigital Gold Monitor`, versión 1.0)

## 2. Fecha
2026-12-04

## 3. Entorno
- **Sistema Operativo Host:** Windows (`d:\Apps\GoldMonitor`), rama Git `main`
- **Contenedores Docker:** `postgres:16-alpine` (`goldmonitor_postgres`, puerto `55432`) y `goldmonitor-backend` (`python:3.12-slim`)
- **Pruebas:** Ejecutadas íntegramente dentro de `goldmonitor-backend` contra bases PostgreSQL 16 reales con rol runtime `goldmonitor_app` (`NOSUPERUSER NOBYPASSRLS`) y fixtures reales grabados (`httpx.MockTransport`).
- **Producción:** Sin acceso ni modificación alguna.

## 4. Objetivo
Implementar el motor global de obtención de cotizaciones `XAU/USD` cada 15 minutos usando **Opción B (`gold-api.com`)** tras una interfaz desacoplada, junto con la sincronización oficial del BCB + carga manual administrada, idempotencia por ventana UTC, bloqueo distribuido en PostgreSQL, circuit breaker y detección de obsolescencia consciente de cierres de fin de semana.

## 5. Alcance
- Verificación en vivo de `https://api.gold-api.com/price/XAU` (`HTTP 200`, `updatedAt` UTC incluido).
- Migración Alembic `0002_add_goldapi_com_provider` (semilla `goldapi_com` y permiso `UPDATE` en `official_exchange_rates`).
- Adaptadores desacoplados: `GoldApiComAdapter` (principal), `GoldApiNetAdapter` (secundario) y `BcbExchangeRateAdapter`.
- Servicios `QuoteIngestionService`, `ExchangeRateService`, `staleness.py` y worker independiente `app.scheduler.worker`.
- Endpoints `GET /api/v1/quotes/latest`, `GET /api/v1/quotes/history`, `POST /api/v1/quotes/ingest-now`, `GET /api/v1/exchange-rates/official/latest`, `GET /api/v1/exchange-rates/official/history`, `POST /api/v1/exchange-rates/official/manual`.

## 6. Actividades realizadas
1. Verificación en vivo del contrato real de `https://api.gold-api.com/price/XAU` (`symbol: "XAU"`, `currency: "USD"`, `price: 3746.27002`, `updatedAt: "2026-12-04T16:19:45Z"`).
2. Creación de fixtures reales en `backend/tests/fixtures/` (`goldapi_com_xau_usd.json`, `goldapi_net_xau_usd.json`, `bcb_ultimo_sample.html`).
3. Implementación de contratos y adaptadores en `backend/app/integrations/providers/`.
4. Implementación de repositorios (`market_quote_repository.py`, `exchange_rate_repository.py`) con `pg_try_advisory_xact_lock`, `ON CONFLICT DO NOTHING` idempotente y precedencia `MANUAL_OVERRIDE` sobre `BCB_AUTO`.
5. Implementación de `staleness.py` (ventana de cierre de mercado XAU Vie 22:00 – Dom 22:00 UTC), `quote_ingestion_service.py` (reintentos exponenciales, circuit breaker, detección `SUCCESS_UNCHANGED`, cálculo interno de `change_abs_usd`/`change_pct` en `Decimal`) y `scheduler/worker.py`.
6. Implementación de routers `quotes.py` y `exchange_rates.py` y suite de pruebas unitarias e integración sobre PostgreSQL 16.

## 7. Archivos creados
- `backend/alembic/versions/0002_add_goldapi_com_provider.py`
- `backend/app/integrations/providers/base.py`
- `backend/app/integrations/providers/goldapi_com.py`
- `backend/app/integrations/providers/goldapi_net.py`
- `backend/app/integrations/providers/bcb.py`
- `backend/app/integrations/providers/factory.py`
- `backend/app/repositories/market_quote_repository.py`
- `backend/app/repositories/exchange_rate_repository.py`
- `backend/app/services/staleness.py`
- `backend/app/services/quote_ingestion_service.py`
- `backend/app/services/exchange_rate_service.py`
- `backend/app/scheduler/worker.py`
- `backend/app/schemas/quotes.py`
- `backend/app/api/v1/quotes.py`
- `backend/app/api/v1/exchange_rates.py`
- `backend/tests/fixtures/goldapi_com_xau_usd.json`
- `backend/tests/fixtures/goldapi_net_xau_usd.json`
- `backend/tests/fixtures/bcb_ultimo_sample.html`
- `backend/tests/unit/test_providers_and_staleness.py`
- `backend/tests/integration/test_quote_engine_and_bcb.py`
- `docs/phases/FASE-2-INFORME.md`

## 8. Archivos modificados
- `.env.example`, `docker-compose.yml` (servicio opcional `worker` bajo profile `worker`)
- `backend/app/core/config.py`, `backend/app/api/v1/router.py`
- `backend/tests/unit/test_app_startup.py`, `backend/tests/integration/test_migrations.py`

## 9. Comandos ejecutados
- `Invoke-WebRequest https://api.gold-api.com/price/XAU` (verificación única en vivo de Opción B).
- `docker compose build backend`
- `docker compose run --rm --no-deps -e TEST_PG_ADMIN_DSN=postgresql://postgres:postgres_dev_password@postgres:5432/postgres -v "${PWD}\backend\tests:/app/tests:ro" -v "${PWD}\backend\pyproject.toml:/app/pyproject.toml:ro" backend sh -c "ruff check --cache-dir /tmp/ruff_cache app tests alembic && pytest -o cache_dir=/tmp/pytest_cache -v"`

## 10. Resultados de pruebas
- **Lint (`ruff check app tests alembic`):** `All checks passed!` — `VERIFICADO`.
- **Suite completa (`pytest -v`):** **`17 passed in 7.85s`** — `VERIFICADO`:
  - `test_alembic_upgrade_downgrade_cycle` (incluye `0002`) — `PASSED`.
  - `test_rls_fail_closed_without_context_and_cross_tenant_isolation` y `test_cross_tenant_api_rls_pool_reuse_and_composite_fk` — `PASSED`.
  - `test_goldapi_com_adapter_parses_real_fixture`, `test_goldapi_com_adapter_handles_errors_and_invalid_payload`, `test_goldapi_net_adapter_parses_fase0_fixture`, `test_bcb_adapter_parses_sample_html`, `test_normalize_bucket_utc`, `test_staleness_weekday_and_weekend_window` — `PASSED`.
  - `test_ingestion_idempotency_unchanged_change_circuit_breaker_and_lock` — `PASSED`.
  - `test_bcb_sync_manual_override_precedence_and_api_endpoints` — `PASSED`.
  - Pruebas unitarias de Fase 1 (6) — `PASSED`.

## 11. Evidencias
- Respuesta en vivo verificada de `gold-api.com`: `{"currency":"USD","currencySymbol":"$","exchangeRate":1.0,"name":"Gold","price":3746.27002,"symbol":"XAU","updatedAt":"2026-12-04T16:19:45Z","updatedAtReadable":"a few seconds ago"}`.
- Salida verificada de Docker test runner: `All checks passed!` y `17 passed, 1 warning in 7.85s`.

## 12. Incidencias resueltas durante FASE 2
1. **Permiso `UPDATE` en `official_exchange_rates`:** `ON CONFLICT DO UPDATE` requería permiso `UPDATE` para `goldmonitor_app`; añadido y revertible en `0002_add_goldapi_com_provider.py`.
2. **Boundary del cooldown en circuit breaker:** Ajustado a `<= cooldown` para que un cooldown de `900s` salte efectivamente el siguiente ciclo de 15 minutos.
3. **Caché de Identity Map tras `on_conflict_do_update`:** Añadido `populate_existing=True` en `session.get(...)` dentro de `ExchangeRateRepository.upsert_official_rate`.

## 13. Riesgos pendientes
- `gold-api.com` en plan gratuito no devuelve `bid`/`ask` (el esquema los contempla opcionales `NULL`); si en el futuro se requieren `bid`/`ask`, la interfaz `GoldQuoteProvider` permite cambiar o combinar proveedor sin impactar dominio.
- El parser de BCB depende de la estructura HTML actual de `ultimo.php`, mitigado con respaldo prioritario `MANUAL_OVERRIDE`.

## 14. Cumplimiento de criterios
- **Completadas:** Todos los puntos del alcance autorizado para Fase 2 implementados y verificados con `17/17` pruebas pasando en PostgreSQL 16 real.

## 15. Dictamen final
**FASE 2 APROBADA Y COMPLETADA.**

## 16. Próxima fase recomendada
**FASE 3 — Motor de precios** (conversión exacta `USD -> BOB` con `31.1034768`, soporte de tipo de cambio oficial BCB vs. manual/personalizado por empresa, cálculo por quilatajes `24K`–`10K` y pureza medida, y endpoints de estadísticas/series convertidas por tenant).
