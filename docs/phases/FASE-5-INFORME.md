# INFORME DE FASE 5 — Alertas

## 1. Identificación de fase
**FASE 5 — Alertas** (`ApoloDigital Gold Monitor`, versión 1.0)

## 2. Fecha
2026-12-04

## 3. Entorno
- **Sistema Operativo Host:** Windows (`d:\Apps\GoldMonitor`), rama Git `main`
- **Contenedores Docker:** `postgres:16-alpine` (`goldmonitor_postgres`, puerto `55432`), `goldmonitor-backend` (`python:3.12-slim`) y `goldmonitor-frontend` (`node:22-alpine`)
- **Producción:** Sin acceso ni modificación alguna.

## 4. Objetivo
Implementar el módulo M06 de alertas internas por empresa: reglas privadas (`TARGET_PRICE`, `UPPER_THRESHOLD`, `LOWER_THRESHOLD`, `PERCENT_CHANGE`, `ABSOLUTE_CHANGE`, `STALE_DATA`, `FETCH_FAILURE`), evaluador con histéresis y rearme anti-duplicados, evaluación aislada por tenant desde el worker, bandeja interna de eventos con lectura confirmada y panel web en React.

## 5. Alcance
- Migración `0003_worker_tenant_registry` (tabla mínima global `active_tenant_registry` sincronizada por trigger para iterar tenants activos en el worker sin debilitar RLS de `tenants`).
- Evaluador puro `alert_evaluator.py`, repositorio `alert_repository.py`, servicio `alert_service.py`, integración en `scheduler/worker.py`, esquemas `schemas/alerts.py` y router `api/v1/alerts.py`.
- Frontend: `AlertsPage.tsx`, `alertService.ts`, rutas protegidas y enlace en barra superior.
- Pruebas unitarias de máquina de estados/histéresis e integración multi-tenant con RLS y RBAC.

## 6. Actividades realizadas
1. Creación de migración `0003_worker_tenant_registry.py` y verificación de ciclo completo `upgrade -> downgrade -> upgrade`.
2. Implementación de `alert_evaluator.py` con estado `ARMED`/`TRIGGERED`, cooldown e histéresis anti-duplicados.
3. Implementación de `alert_repository.py`, `alert_service.py` (evaluación en sesiones RLS independientes por tenant) y `api/v1/alerts.py`.
4. Integración en `scheduler/worker.py` (`run_cycle`).
5. Implementación de `AlertsPage.tsx` y `alertService.ts` en `frontend/`.
6. Ejecución de suite completa backend (`ruff` + `23/23 pytest`) y frontend (`tsc -b && vite build` + `vitest run`).

## 7. Archivos creados
- `backend/alembic/versions/0003_worker_tenant_registry.py`
- `backend/app/services/alert_evaluator.py`
- `backend/app/schemas/alerts.py`
- `backend/app/repositories/alert_repository.py`
- `backend/app/services/alert_service.py`
- `backend/app/api/v1/alerts.py`
- `backend/tests/unit/test_alert_evaluator.py`
- `backend/tests/integration/test_alerts_and_isolation.py`
- `frontend/src/services/alertService.ts`
- `frontend/src/pages/AlertsPage.tsx`
- `docs/phases/FASE-5-INFORME.md`

## 8. Archivos modificados
- `backend/app/api/v1/router.py`, `backend/app/scheduler/worker.py`
- `backend/tests/unit/test_app_startup.py`, `backend/tests/integration/test_migrations.py`, `backend/tests/integration/test_pricing_and_tenant_rates.py`, `backend/tests/integration/test_quote_engine_and_bcb.py`
- `frontend/src/types/api.ts`, `frontend/src/components/Layout.tsx`, `frontend/src/App.tsx`

## 9. Comandos ejecutados
- `docker compose run ... backend sh -c "ruff check ... && pytest -v"`
- `docker build -t goldmonitor-frontend ./frontend`
- `docker run --rm goldmonitor-frontend npm run test`

## 10. Resultados de pruebas
- **Backend Lint (`ruff`):** `All checks passed!` — `VERIFICADO`.
- **Backend Suite (`pytest -v`):** **`23 passed in 14.29s`** — `VERIFICADO`.
- **Frontend Build (`tsc -b && vite build`):** `✓ built in 8.91s` — `VERIFICADO`.
- **Frontend Tests (`vitest run`):** **`3 passed (3)`** — `VERIFICADO`.

## 11. Evidencias
- Evaluación multi-tenant: con precio `3746.27 USD/oz`, Empresa A (`13.50 BOB/USD`) disparó evento (`>= 1500 BOB/g`), Empresa B (`12.03 BOB/USD`) no disparó, la segunda evaluación produjo `0` duplicados y el acceso cruzado de lectura devolvió `HTTP 404` por RLS.

## 12. Incidencias
- Se aisló la tabla `market_quotes` / `official_exchange_rates` al inicio de las pruebas de integración y se usó una base temporal propia en `test_migrations.py` para garantizar independencia total del orden de ejecución de `pytest`.

## 13. Riesgos pendientes
- Ninguno bloqueante para Fase 6.

## 14. Cumplimiento de criterios
- **Completadas:** Todos los entregables de Fase 5 implementados y verificados en backend y frontend.

## 15. Dictamen final
**FASE 5 APROBADA Y COMPLETADA.**

## 16. Próxima fase recomendada
**FASE 6 — Herramientas comerciales** (M07 Calculadora de pureza y quilatajes, M08 Simulador comercial La Paz / Apolo con persistencia privada RLS e informes/exportación).
