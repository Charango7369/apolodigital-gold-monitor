# Auditoría Técnica Independiente y Preparación de Producción — ApoloDigital Gold Monitor

**Fecha:** 2026-12-04  
**Rama:** `main`  
**Alcance:** Certificación integral del producto (Fases 0 a 7) previa a despliegue en Railway / Cloudflare Pages.

---

## 1. Matriz de Decisiones de Negocio (D01–D12)

| Código | Decisión | Estado de cumplimiento | Evidencia |
|---|---|---|---|
| D01 | Proveedor internacional | `VERIFICADO` | Actualizado con autorización a Opción B (`gold-api.com`) en `GoldApiComAdapter`, manteniendo interfaz desacoplada y `GoldApiNetAdapter`. |
| D02 | Tipo de cambio | `VERIFICADO` | TCO oficial BCB (`BCB_AUTO` + `MANUAL_OVERRIDE`) y tasas privadas configurables por empresa (`MANUAL_TENANT`, `CUSTOM_COMPANY`, `REFERENTIAL`). |
| D03 | Arquitectura SaaS multiempresa | `VERIFICADO` | Implementada desde migración `0001` con `tenant_id`, FKs compuestas y PostgreSQL RLS. |
| D04 / D05 | Mercado Bolivia (La Paz / Apolo) | `VERIFICADO` | `city_focus` en empresas y `city_context` (`LA_PAZ`, `APOLO`, `OTHER`) en simulaciones. |
| D06 | Actualización cada 15 minutos | `VERIFICADO` | Worker independiente (`app.scheduler.worker`) con ventanas UTC `:00/:15/:30/:45`, `pg_advisory_xact_lock` e idempotencia. |
| D07 | Alertas en panel web | `VERIFICADO` | Reglas privadas, histéresis/rearme, eventos por tenant y bandeja `AlertsPage`. |
| D08–D10 | PostgreSQL + FastAPI + React/TS | `VERIFICADO` | PostgreSQL 16 (`NUMERIC`, `TIMESTAMPTZ`), FastAPI + SQLAlchemy 2.0 + Alembic, React 19 + TS + Vite + Tailwind + Recharts. |
| D11 | Infraestructura Railway | `PENDIENTE DE DESPLIEGUE` | Dockerfiles reproducibles listos; sin despliegue automático ejecutado (prohibido sin autorización expresa). |

---

## 2. Cobertura de las 10 Categorías de Pruebas (Sección 14)

| Categoría | Estado | Evidencia verificada |
|---|---|---|
| 1. Unitarias | `VERIFICADO` | 15 pruebas unitarias (`test_pricing_math.py`, `test_commercial_math.py`, `test_alert_evaluator.py`, `test_providers_and_staleness.py`, `test_security_passwords_jwt.py`, `test_app_startup.py`). |
| 2. Integración | `VERIFICADO` | 7 pruebas de integración sobre PostgreSQL 16 real (`test_quote_engine_and_bcb.py`, `test_pricing_and_tenant_rates.py`, `test_alerts_and_isolation.py`, `test_commercial_simulations.py`, `test_recovery_and_resilience.py`, `test_migrations.py`). |
| 3. Contratos de API | `VERIFICADO` | Validación Pydantic v2, OpenAPI (`/openapi.json` HTTP 200) y fixtures grabados reales de `gold-api.com`, `goldapi.net` y `bcb.gob.bo`. |
| 4. Base de datos | `VERIFICADO` | `NUMERIC` en montos/tasas, `CHECK` positivos, FKs compuestas entre tablas privadas, inmutabilidad de simulaciones y auditoría append-only. |
| 5. Migraciones | `VERIFICADO` | `test_alembic_upgrade_downgrade_cycle`: `0001 -> 0002 -> 0003 -> base -> head` sobre base limpia. |
| 6. Seguridad | `VERIFICADO` | Argon2id, JWT HS256, RBAC (`OWNER`/`ADMIN`/`ANALYST`/`VIEWER`), `0` secretos en código, neutralización CSV injection. |
| 7. Multi-tenant / RLS | `VERIFICADO` | `test_rls_multitenant.py`: rol `goldmonitor_app` (`NOSUPERUSER NOBYPASSRLS`) fail-closed sin contexto (`0` filas), aislamiento Tenant A ↔ B, `pool_size=1` sin contexto residual, `INSERT` forjado bloqueado por RLS. |
| 8. Recuperación ante fallos | `VERIFICADO` | `test_recovery_and_resilience.py` + circuit breaker + conservación de última cotización válida + `is_stale` y ventana de fin de semana. |
| 9. Frontend | `VERIFICADO` | Compilación estricta `tsc -b && vite build` + `vitest run` (`3 passed`) cubriendo `FreshnessBadge` (`STALE`/`MARKET_CLOSED`/`FRESH`), `KaratTable` y `LoginPage`. |
| 10. Regresión | `VERIFICADO` | Suite completa ejecutada tras el último cambio: `27/27` backend (`pytest -v`), `0` errores `ruff`, `3/3` frontend (`vitest`), `vite build` exitoso. |

---

## 3. Hallazgos de Auditoría de Código

- **Secretos en repositorio:** `0` coincidencias de API keys ni `.env` versionados.
- **Uso de `float` en dinero:** `0` usos de `float()` en lógica financiera o matemática (`quote_ingestion_service.py` usa `float()` únicamente para calcular segundos de `time.sleep` en reintentos).
- **Aislamiento RLS:** Todas las tablas privadas tienen `ENABLE` + `FORCE ROW LEVEL SECURITY` y claves únicas/FK compuestas `(tenant_id, id)`.

---

## 4. Checklist Pre-Despliegue (Railway + Cloudflare Pages)

*(No ejecutado automáticamente por regla §4.2)*

1. Crear base PostgreSQL en Railway y roles separados `goldmonitor_owner` (migraciones) y `goldmonitor_app` (`NOSUPERUSER NOBYPASSRLS`).
2. Configurar variables de entorno en Railway (`DATABASE_URL`, `DATABASE_MIGRATION_URL`, `JWT_SECRET_KEY` aleatoria ≥ 32 bytes, `GOLD_QUOTE_PROVIDER=goldapi_com`, `CORS_ORIGINS`, `SCHEDULER_ENABLED=true` solo en el servicio **worker**).
3. Ejecutar `alembic upgrade head` usando `DATABASE_MIGRATION_URL` antes de iniciar tráfico.
4. Crear el primer usuario `is_platform_admin = true` mediante script controlado fuera del repositorio público.
5. Desplegar servicio API (`uvicorn app.main:app`) y servicio Worker independiente (`python -m app.scheduler.worker`).
6. Desplegar `frontend/` en Cloudflare Pages apuntando `VITE_API_BASE_URL` al dominio HTTPS del backend.
