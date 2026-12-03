# Decisión 003: Estructura Definitiva del Proyecto y Stack Técnico

**Fecha:** 2026-12-03  
**Estado:** `APROBADA EN FASE 0` (pendiente autorización de ejecución en Fase 1)

---

## 1. Justificación de la Estructura del Repositorio

Siguiendo la Sección 12 del Prompt Maestro, se adopta una estructura **monorepo limpio** con separación estricta entre Backend, Frontend y Documentación auditable:

```text
GoldMonitor/
├── backend/
│   ├── app/
│   │   ├── api/                 # Routers HTTP FastAPI (delgados: validación I/O, auth, delegación a services)
│   │   │   └── v1/
│   │   ├── core/                # Configuración tipada (pydantic-settings), logging estructurado, excepciones, constantes matemáticas
│   │   ├── db/                  # Engine SQLAlchemy 2.0, SessionLocal, helper transaccional RLS por tenant
│   │   ├── models/              # Modelos ORM SQLAlchemy 2.0 (globales y tenant-scoped)
│   │   ├── schemas/             # Contratos Pydantic v2 (Request/Response estrictos)
│   │   ├── repositories/        # Acceso a datos puro (sin lógica de negocio ni reglas comerciales)
│   │   ├── services/            # Lógica de negocio por módulo M01..M11
│   │   ├── integrations/        # Clientes HTTP externos (HTTPX) y adaptadores
│   │   │   └── providers/       # Interfaces abstractas + implementaciones (GoldAPI, BCB)
│   │   ├── scheduler/           # Worker independiente de 15 min (lock, idempotencia, cuotas, alertas)
│   │   ├── security/            # Argon2id, JWT, resolución de tenant, dependencias RBAC
│   │   └── main.py              # Ensamblaje FastAPI, middlewares, handlers de error centralizados
│   ├── alembic/                 # Migraciones versionadas (incluyendo políticas RLS y triggers/constraints)
│   ├── tests/
│   │   ├── unit/
│   │   ├── integration/
│   │   ├── security/            # Pruebas negativas multi-tenant y RLS
│   │   └── fixtures/            # Respuestas reales grabadas (GoldAPI / BCB)
│   ├── Dockerfile
│   ├── pyproject.toml           # Dependencias fijadas y configuración de pytest/ruff/mypy
│   └── requirements.txt         # Export reproducible para Railway/Docker
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── services/            # Cliente HTTP tipado por módulo
│   │   ├── hooks/
│   │   ├── charts/              # Wrappers Recharts
│   │   ├── types/               # Contratos TypeScript alineados con OpenAPI
│   │   └── context/             # Estado de sesión y tenant activo (derivado del token/API)
│   ├── index.html
│   ├── package.json
│   ├── tsconfig.json
│   └── Dockerfile
├── docs/
│   ├── architecture/
│   ├── phases/
│   ├── decisions/
│   ├── audits/
│   ├── database/
│   └── testing/
├── docker-compose.yml           # PostgreSQL 16 + backend + worker local de desarrollo/pruebas
├── .env.example
├── .gitignore
└── README.md
```

### Por qué esta estructura
- **Desacoplamiento por capas (`api` → `services` → `repositories` → `db`):** Evita que los routers FastAPI concentren lógica de negocio o SQL directo, y permite probar matemática, alertas y simulaciones en pruebas unitarias rápidas sin levantar HTTP.
- **Módulo `integrations/providers` desacoplado:** Aísla el contrato real de GoldAPI.net y del BCB detrás de interfaces (`Protocol`/ABC), facilitando sustituir proveedores si cambia la licencia o falla un proveedor.
- **Scheduler separado de los workers HTTP:** Evita que múltiples réplicas HTTP de FastAPI en Railway dupliquen consultas a GoldAPI cada 15 minutos.

---

## 2. Decisiones Técnicas del Stack (sin introducir tecnologías no justificadas)

| Componente | Tecnología | Justificación / Nota de entorno |
|---|---|---|
| Runtime Python | **Python 3.12** en Docker/Railway (compatible con local) | En Windows local está `Python 3.14.4`; Python 3.12 garantiza compatibilidad madura de ruedas binarias (`psycopg`, `argon2-cffi`, `pydantic-core`, `sqlalchemy`) en producción y CI. |
| Framework API | **FastAPI** + **Pydantic v2** | Validación estricta de tipos, generación OpenAPI para tipar frontend y asincronía limpia. |
| ORM y Driver PG | **SQLAlchemy 2.0** + **psycopg (v3)** (o `asyncpg`) | Soporte nativo de `Numeric`/`Decimal`, transacciones explícitas para `SET LOCAL` RLS y Alembic. |
| Migraciones | **Alembic** | Control versionado de esquema, índices, constraints y sentencias `ENABLE/FORCE ROW LEVEL SECURITY`. |
| Base de datos | **PostgreSQL 16** | `NUMERIC`, timestamps `TIMESTAMPTZ` UTC, Row Level Security nativo, `pg_advisory_lock`. |
| Cliente HTTP | **HTTPX** | Timeouts granulares (connect/read), transporte asíncrono/síncrono testeable con `MockTransport`. |
| Seguridad | **Argon2id** (`argon2-cffi` / `pwdlib`) + **JWT** (`PyJWT`) | Hashing resistente a GPU y tokens firmados de vida corta + refresh/revocación según diseño de Fase 1. |
| Pruebas | **Pytest** + `pytest-asyncio` | Suite unificada para unitarias, integración, migraciones, aislamiento multi-tenant y recuperación. |
| Frontend | **React + TypeScript + Vite + Tailwind CSS + Recharts** | Alineado 100% con Sección 5 del Prompt Maestro. |
