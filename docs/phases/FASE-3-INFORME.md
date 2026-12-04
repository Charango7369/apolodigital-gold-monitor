# INFORME DE FASE 3 — Motor de Precios

## 1. Identificación de fase
**FASE 3 — Motor de precios** (`ApoloDigital Gold Monitor`, versión 1.0)

## 2. Fecha
2026-12-04

## 3. Entorno
- **Sistema Operativo Host:** Windows (`d:\Apps\GoldMonitor`), rama Git `main`
- **Contenedores Docker:** `postgres:16-alpine` (`goldmonitor_postgres`, puerto `55432`) y `goldmonitor-backend` (`python:3.12-slim`)
- **Pruebas:** Ejecutadas dentro de `goldmonitor-backend` contra PostgreSQL 16 real con rol runtime `goldmonitor_app` (`NOSUPERUSER NOBYPASSRLS`).
- **Producción:** Sin acceso ni modificación alguna.

## 4. Objetivo
Implementar la conversión exacta `USD -> BOB` basada en `Decimal` (`31.1034768` g/oz troy), el cálculo por quilatajes (`24K`, `22K`, `18K`, `14K`, `10K`) y pureza medida personalizada, la gestión privada de tipos de cambio por empresa bajo RLS, y las estadísticas históricas convertidas.

## 5. Alcance
- Módulo matemático puro `pricing_math.py` (`Decimal` sin `float`, redondeo `ROUND_HALF_UP` solo al presentar).
- Repositorio privado `tenant_exchange_rate_repository.py` y servicio `pricing_service.py` (resolución `OFFICIAL_BCB` vs `MANUAL_TENANT` / `CUSTOM_COMPANY` / `REFERENTIAL`, auditoría automática).
- Endpoints `/api/v1/pricing/current`, `/api/v1/pricing/history`, `/api/v1/pricing/exchange-rates` (`GET`/`POST`), `/api/v1/pricing/settings` (`PUT`).
- Pruebas unitarias matemáticas (vectores de referencia de Fase 0) e integración multi-tenant con aislamiento RLS.

## 6. Actividades realizadas
1. Implementación de `pricing_math.py` con conversión exacta `oz troy -> g USD -> g BOB -> pureza` y redondeo exclusivo de presentación.
2. Implementación de `tenant_exchange_rate_repository.py`, `schemas/pricing.py`, `pricing_service.py` y `api/v1/pricing.py`.
3. Registro de auditoría en `tenant_audit_logs` al crear tasas privadas o modificar `tenant_pricing_settings`.
4. Implementación y ejecución de `test_pricing_math.py` y `test_pricing_and_tenant_rates.py` junto con toda la suite de regresión.

## 7. Archivos creados
- `backend/app/services/pricing_math.py`
- `backend/app/repositories/tenant_exchange_rate_repository.py`
- `backend/app/schemas/pricing.py`
- `backend/app/services/pricing_service.py`
- `backend/app/api/v1/pricing.py`
- `backend/tests/unit/test_pricing_math.py`
- `backend/tests/integration/test_pricing_and_tenant_rates.py`
- `docs/phases/FASE-3-INFORME.md`

## 8. Archivos modificados
- `backend/app/api/v1/router.py`
- `backend/tests/unit/test_app_startup.py`
- `backend/tests/integration/test_quote_engine_and_bcb.py` (aislamiento explícito de estado inicial de `market_quotes`)

## 9. Comandos ejecutados
- `docker compose build backend`
- `docker compose run --rm --no-deps -e TEST_PG_ADMIN_DSN=postgresql://postgres:postgres_dev_password@postgres:5432/postgres -v "${PWD}\backend\tests:/app/tests:ro" -v "${PWD}\backend\pyproject.toml:/app/pyproject.toml:ro" backend sh -c "ruff check --cache-dir /tmp/ruff_cache app tests alembic && pytest -o cache_dir=/tmp/pytest_cache -v"`

## 10. Resultados de pruebas
- **Lint (`ruff check app tests alembic`):** `All checks passed!` — `VERIFICADO`.
- **Suite completa (`pytest -v`):** **`20 passed in 10.00s`** — `VERIFICADO`:
  - `test_exact_troy_ounce_bob_and_karat_reference_vectors` y `test_invalid_inputs_raise_value_error` — `PASSED`.
  - `test_pricing_conversion_tenant_rates_history_stats_and_rls_isolation` — `PASSED` (aislamiento Empresa A `13.50` vs Empresa B `12.03`, pureza medida `0.8950`, estadísticas `min/max/avg`, RBAC `VIEWER` `403`, auditoría).
  - Regresión completa de Fases 1 y 2 (`17` pruebas) — `PASSED`.

## 11. Evidencias
- Salida verificada: `All checks passed!` y `20 passed, 1 warning in 10.00s`.

## 12. Incidencias
- Se aisló explícitamente el estado inicial de `market_quotes` en `test_quote_engine_and_bcb.py` para evitar interferencia de orden al compartir base de sesión con `test_pricing_and_tenant_rates.py`.

## 13. Riesgos pendientes
- Ninguno bloqueante para Fase 4.

## 14. Cumplimiento de criterios
- **Completadas:** Todos los entregables de Fase 3 implementados y verificados con `20/20` pruebas pasando sobre PostgreSQL 16 real.

## 15. Dictamen final
**FASE 3 APROBADA Y COMPLETADA.**

## 16. Próxima fase recomendada
**FASE 4 — Frontend y dashboard** (React + TypeScript + Vite + Tailwind CSS + Recharts: login, selección de empresa, visualización de cotización vigente con indicador `FRESH`/`MARKET_CLOSED`/`STALE`, tipo de cambio activo, desglose `24K`–`10K`, gráficos históricos y configuración de tasas de empresa).
