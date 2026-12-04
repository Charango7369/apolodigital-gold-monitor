# INFORME DE FASE 1 — Infraestructura y Fundamentos

## 1. Identificación de fase
**FASE 1 — Infraestructura y fundamentos** (`ApoloDigital Gold Monitor`, versión 1.0)

## 2. Fecha
2026-12-04

## 3. Entorno
- **Sistema Operativo Host:** Windows (`d:\Apps\GoldMonitor`), rama Git `main`
- **Contenedores Docker:** `postgres:16-alpine` (`goldmonitor_postgres` en puerto `55432`, sin colisión con otros proyectos de ApoloDigital en `5432`–`5436` / `8000`) y `goldmonitor-backend` (`python:3.12-slim`)
- **Base de datos de pruebas:** PostgreSQL 16 real, bases temporales por sesión con rol dueño `goldmonitor_owner` y rol runtime `goldmonitor_app` (`NOSUPERUSER NOBYPASSRLS`)
- **Nota de entorno Windows:** La ejecución directa de `.venv\Scripts\python.exe` en `D:` fue bloqueada por Control de Aplicaciones de Windows (`os error 4551`), por lo que la suite completa se ejecutó dentro del contenedor reproducible `goldmonitor-backend` (`Python 3.12.16`).
- **Producción:** Sin acceso ni modificación alguna.

## 4. Objetivo
Implementar la infraestructura reproducible del proyecto, el backend modular FastAPI + SQLAlchemy 2.0, la migración inicial Alembic con entidades globales y privadas multiempresa, el aislamiento estricto por PostgreSQL Row Level Security (RLS), la autenticación Argon2id + JWT, la administración inicial de empresas/usuarios/auditoría y verificar todo mediante pruebas reales en PostgreSQL.

## 5. Alcance
- Estructura monorepo backend + Docker Compose + `.env.example` + `README.md`.
- Modelos ORM SQLAlchemy 2.0 globales y privados (`NUMERIC`, `TIMESTAMPTZ` UTC, FKs compuestas).
- Migración inicial reversible `0001_initial_schema_and_rls.py` con `ENABLE` + `FORCE ROW LEVEL SECURITY` y semillas iniciales (`providers`, `purity_catalog`).
- Seguridad Argon2id, JWT, RBAC y resolución de membresías por `app_auth_user_memberships(uuid)`.
- Suite de pruebas unitarias, de migraciones y negativas multi-tenant/RLS.
- **Fuera de alcance en Fase 1:** Integración activa GoldAPI/BCB y scheduler (Fase 2), motor de precios/estadísticas (Fase 3), Frontend completo (Fase 4).

## 6. Actividades realizadas
1. Configuración de `docker-compose.yml` (puertos `55432` y `8010` para evitar colisiones con otros contenedores de ApoloDigital), `backend/Dockerfile`, `.env.example`, `backend/requirements.txt` y `backend/pyproject.toml`.
2. Implementación de `core/` (`config.py`, `constants.py`, `exceptions.py`, `logging.py`) y `db/` (`base.py`, `session.py` con `set_config(..., true)` y limpieza `RESET` segura en el evento `checkin` del pool).
3. Implementación de modelos ORM (`global_models.py`, `tenant_models.py`) y migración inicial `0001_initial_schema_and_rls.py` (con permisos mínimos para `goldmonitor_app` y `tenant_audit_logs` append-only).
4. Implementación de `security/` (`passwords.py`, `jwt.py`, `dependencies.py`), `repositories/` (`user_repository.py`, `tenant_repository.py`, `audit_repository.py`), `services/` (`auth_service.py`, `tenant_service.py`) y `api/v1/` (`health.py`, `auth.py`, `tenants.py`, `router.py`, `main.py`).
5. Ejecución de `ruff check` y `pytest -v` dentro del contenedor `goldmonitor-backend` contra `goldmonitor_postgres` (`postgres:16-alpine`).

## 7. Archivos creados
- `.env.example`, `README.md`, `docker-compose.yml`
- `backend/Dockerfile`, `backend/requirements.txt`, `backend/pyproject.toml`, `backend/alembic.ini`
- `backend/alembic/env.py`, `backend/alembic/script.py.mako`, `backend/alembic/versions/0001_initial_schema_and_rls.py`
- `backend/app/main.py` y paquetes `core/`, `db/`, `models/`, `schemas/`, `repositories/`, `services/`, `security/`, `api/v1/`, `integrations/`, `scheduler/`
- `backend/tests/conftest.py`, `backend/tests/unit/test_security_passwords_jwt.py`, `backend/tests/unit/test_app_startup.py`, `backend/tests/integration/test_migrations.py`, `backend/tests/security/test_rls_multitenant.py`
- `docs/phases/FASE-1-INFORME.md`

## 8. Archivos modificados
- `.gitignore` (agregados `.pgdata/` y `.local/`).

## 9. Comandos ejecutados
- `docker compose up -d postgres --wait`
- `docker compose build backend`
- `docker compose run --rm --no-deps -e TEST_PG_ADMIN_DSN=postgresql://postgres:postgres_dev_password@postgres:5432/postgres -v "${PWD}\backend\tests:/app/tests:ro" -v "${PWD}\backend\pyproject.toml:/app/pyproject.toml:ro" backend sh -c "ruff check --cache-dir /tmp/ruff_cache app tests alembic && pytest -o cache_dir=/tmp/pytest_cache -v"`

## 10. Resultados de pruebas
- **Lint (`ruff check app tests alembic`):** `All checks passed!` — `VERIFICADO`.
- **Suite completa (`pytest -v` sobre PostgreSQL 16 real):** `9 passed in 5.25s` — `VERIFICADO`:
  - `tests/integration/test_migrations.py::test_alembic_upgrade_downgrade_cycle` — `PASSED` (`upgrade head` → `downgrade base` → `upgrade head`).
  - `tests/security/test_rls_multitenant.py::test_rls_fail_closed_without_context_and_cross_tenant_isolation` — `PASSED` (rol `goldmonitor_app` sin contexto devuelve 0 filas).
  - `tests/security/test_rls_multitenant.py::test_cross_tenant_api_rls_pool_reuse_and_composite_fk` — `PASSED` (aislamiento Tenant A vs B, multi-membresía con `switch-tenant`, RBAC `VIEWER`/`ADMIN`, `INSERT` forjado bloqueado por RLS, reutilización de conexión con `pool_size=1` sin contexto residual, FK compuesta entre tenants rechazada).
  - `tests/unit/test_app_startup.py::test_health_endpoint_and_routes_registered` — `PASSED`.
  - `tests/unit/test_security_passwords_jwt.py` (5 pruebas: Argon2id hash/verify/salts, JWT roundtrip/expirado/alterado) — `PASSED`.

## 11. Evidencias
- Contenedor `goldmonitor_postgres` activo (`postgres:16-alpine`, `healthy`, puerto `55432->5432`).
- Salida verificada de Docker test runner: `All checks passed!` y `9 passed, 1 warning in 5.25s`.

## 12. Incidencias resueltas durante FASE 1
1. **Colisión de puertos locales:** Puertos `5432`–`5436` y `8000` ocupados por otros proyectos; se aislaron los puertos de GoldMonitor en `55432` (PostgreSQL) y `8010` (Backend).
2. **Estado `INTRANS` en pool `psycopg` v3:** El listener `checkin` dejó la conexión en transacción tras `RESET`; se corrigió realizando `rollback()` + `autocommit=True` temporal antes de `RESET` y restaurando `autocommit`.
3. **Tipo `INET` con `TestClient`:** `"testclient"` fallaba al insertarse en `tenant_audit_logs.ip_address`; se validó con `ipaddress.ip_address`.
4. **`FORCE ROW LEVEL SECURITY` en login/downgrade:** Se ajustaron las políticas `SELECT` de `tenants` y `tenant_users` para soportar `app.current_user_id` (solo lectura de membresías propias) manteniendo `INSERT`/`UPDATE`/`DELETE` estrictos por `app.current_tenant_id`, y se añadió `DROP POLICY IF EXISTS tenants_select_policy ON tenants` en `downgrade()`.

## 13. Riesgos pendientes
- **Control de aplicaciones Windows (`os error 4551`):** Mientras persista la política local sobre ejecutables en `D:\`, la ejecución de pruebas Python debe realizarse vía Docker (`goldmonitor-backend`).
- **Pendientes de negocio de Fase 0:** Licencia SaaS y plan de pago de GoldAPI.net para el polling cada 15 min en producción (no bloquea Fase 2 en modo dev con mocks/fixtures).

## 14. Cumplimiento de criterios
- **Completadas:** Todos los entregables de infraestructura, ORM, migración reversible, RLS, autenticación Argon2id/JWT, multiempresa, auditoría y suite completa de pruebas en PostgreSQL real (`9/9 passed`).
- **Pendientes:** Commit de Fase 1 y autorización para iniciar Fase 2.

## 15. Dictamen final
**FASE 1 APROBADA Y COMPLETADA.**  
Todos los criterios de arquitectura, seguridad multi-tenant (RLS fail-closed, pooling limpio, FKs compuestas), migraciones reversibles y calidad (`ruff` + `9/9 pytest`) han sido verificados contra PostgreSQL 16 real.

## 16. Próxima fase recomendada
**FASE 2 — Motor de cotizaciones** (adaptador desacoplado GoldAPI.net con fixtures reales de Fase 0, adaptador BCB + respaldo manual, scheduler independiente cada 15 min con `pg_advisory_lock`, idempotencia por ventana UTC, control de cuota y detección de cotizaciones obsoletas).
