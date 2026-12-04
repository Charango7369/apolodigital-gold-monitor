# ApoloDigital Gold Monitor

Plataforma SaaS multiempresa para el monitoreo y análisis del precio internacional del oro (`XAU/USD`), conversión exacta a bolivianos (`BOB`), gestión de tipos de cambio (Oficial BCB y configurables por empresa), alertas internas y simulación comercial enfocada en Bolivia (La Paz y Apolo).

## Estado del Desarrollo

- **FASE 0:** Completada ([FASE-0-INFORME.md](docs/phases/FASE-0-INFORME.md))
- **FASE 1:** En ejecución (Infraestructura, PostgreSQL + RLS multi-tenant, Alembic, Autenticación Argon2id/JWT, Gestión de Tenants y Auditoría)

## Documentación Técnica

- [Arquitectura del Sistema](docs/architecture/01-system-architecture.md)
- [Seguridad Multi-Tenant y PostgreSQL RLS](docs/architecture/02-multitenant-rls-security.md)
- [Modelo de Datos Conceptual](docs/database/01-conceptual-er-model.md)
- [Especificación Matemática y Pruebas](docs/testing/01-math-and-verification-spec.md)
- [Verificación GoldAPI.net](docs/decisions/001-goldapi-verification.md)
- [Verificación BCB](docs/decisions/002-bcb-exchange-rate.md)
- [Estructura y Stack](docs/decisions/003-project-structure-and-stack.md)
