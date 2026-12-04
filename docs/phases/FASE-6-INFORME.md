# INFORME DE FASE 6 — Herramientas Comerciales

## 1. Identificación de fase
**FASE 6 — Herramientas comerciales** (`ApoloDigital Gold Monitor`, versión 1.0)

## 2. Fecha
2026-12-04

## 3. Entorno
- **Sistema Operativo Host:** Windows (`d:\Apps\GoldMonitor`), rama Git `main`
- **Contenedores Docker:** `postgres:16-alpine` (`goldmonitor_postgres`, puerto `55432`), `goldmonitor-backend` (`python:3.12-slim`) y `goldmonitor-frontend` (`node:22-alpine`)
- **Producción:** Sin acceso ni modificación alguna.

## 4. Objetivo
Implementar las herramientas comerciales M07 (Calculadora de pureza y quilatajes) y M08 (Simulador comercial BUY/SELL para La Paz y Apolo) con persistencia inmutable bajo RLS, auditoría y exportación de informes CSV protegidos contra inyección de fórmulas.

## 5. Alcance
- Cálculo puro `Decimal` (`commercial_math.py`) con pureza teórica (`24K`–`10K`) y reemplazo por pureza medida, márgenes `BUY`/`SELL` y sanitización CSV.
- Repositorio `simulation_repository.py`, esquemas `schemas/commercial.py`, servicio `commercial_service.py` y router `api/v1/commercial.py`.
- Frontend `CommercialPage.tsx`, `commercialService.ts`, rutas protegidas y enlace en `Layout.tsx`.
- Pruebas unitarias matemáticas/CSV e integración de inmutabilidad, RLS, RBAC y auditoría.

## 6. Actividades realizadas
1. Implementación de `commercial_math.py`, `simulation_repository.py`, `schemas/commercial.py`, `commercial_service.py` y `api/v1/commercial.py`.
2. Registro de auditoría `TENANT_SIMULATION_CREATED` en `tenant_audit_logs`.
3. Implementación de `CommercialPage.tsx` y `commercialService.ts` en `frontend/`.
4. Ejecución de suite completa backend (`ruff` + `26/26 pytest`) y frontend (`tsc -b && vite build` + `vitest run`).

## 7. Archivos creados
- `backend/app/services/commercial_math.py`
- `backend/app/schemas/commercial.py`
- `backend/app/repositories/simulation_repository.py`
- `backend/app/services/commercial_service.py`
- `backend/app/api/v1/commercial.py`
- `backend/tests/unit/test_commercial_math.py`
- `backend/tests/integration/test_commercial_simulations.py`
- `frontend/src/services/commercialService.ts`
- `frontend/src/pages/CommercialPage.tsx`
- `docs/phases/FASE-6-INFORME.md`

## 8. Archivos modificados
- `backend/app/api/v1/router.py`, `backend/tests/unit/test_app_startup.py`
- `frontend/src/types/api.ts`, `frontend/src/components/Layout.tsx`, `frontend/src/App.tsx`

## 9. Comandos ejecutados
- `docker compose build backend`
- `docker compose run --rm --no-deps ... backend sh -c "ruff check ... && pytest -v"`
- `docker build -t goldmonitor-frontend ./frontend`
- `docker run --rm goldmonitor-frontend npm run test`

## 10. Resultados de pruebas
- **Backend Lint (`ruff`):** `All checks passed!` — `VERIFICADO`.
- **Backend Suite (`pytest -v`):** **`26 passed in 20.15s`** — `VERIFICADO`.
- **Frontend Build (`tsc -b && vite build`):** `✓ built in 15.64s` — `VERIFICADO`.
- **Frontend Tests (`vitest run`):** **`3 passed (3)`** — `VERIFICADO`.

## 11. Evidencias
- Simulación guardada mantuvo inmutable su `total_bob` y `exchange_rate_used` (`12.03`) tras cambiar la tasa de la empresa a `14.00`; Empresa B recibió `[]` en `/simulations`; CSV exportó `'=SUM(A1:A2)` neutralizado; `VIEWER` recibió `HTTP 403` al intentar persistir.

## 12. Incidencias
Ninguna.

## 13. Riesgos pendientes
Ninguno bloqueante para Fase 7.

## 14. Cumplimiento de criterios
- **Completadas:** Todos los entregables de Fase 6 implementados y verificados en backend y frontend.

## 15. Dictamen final
**FASE 6 APROBADA Y COMPLETADA.**

## 16. Próxima fase recomendada
**FASE 7 — Certificación** (auditoría técnica independiente, verificación integral de las 10 categorías de pruebas, revisión de seguridad/secretos, verificación de recuperación tras reinicio y lista de verificación de despliegue en Railway/Cloudflare sin ejecutar despliegue automático).
