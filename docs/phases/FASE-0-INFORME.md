# INFORME DE FASE 0 — Investigación y Validación

## 1. Identificación de fase
**FASE 0 — Investigación y validación** (`ApoloDigital Gold Monitor`, versión 1.0)

## 2. Fecha
2026-12-03

## 3. Entorno
- **Sistema Operativo:** Windows (`d:\Apps\GoldMonitor`)
- **Rama Git:** `main` (repositorio local recién inicializado en esta fase)
- **Herramientas verificadas:** `git` (`C:\Program Files\Git\cmd\git.exe`), `Python 3.14.4`, `Node.js v24.14.1`, `npm 11.11.0`, `Docker 29.9.3`, `alembic.exe`
- **No instalado localmente:** `psql` (`NOT FOUND`)
- **Producción:** Inexistente / sin acceso ni modificación alguna.

## 4. Objetivo
Validar técnica, matemática, legal y operativamente las fuentes externas (GoldAPI.net y Banco Central de Bolivia), definir la arquitectura SaaS multiempresa con PostgreSQL RLS, diseñar el modelo de datos conceptual y justificar la estructura del repositorio antes de escribir código de aplicación.

## 5. Alcance
- Investigación en vivo y documental de GoldAPI.net y Banco Central de Bolivia (BCB).
- Validación de reglas matemáticas con `Decimal` sobre datos reales.
- Especificación de arquitectura modular, motor de 15 minutos, seguridad multi-tenant (RLS) y modelo de datos ER.
- Inicialización de repositorio Git local y creación exclusiva de `.gitignore` y documentación bajo `docs/`.
- **Fuera de alcance en Fase 0:** Creación de código fuente backend/frontend, migraciones Alembic, despliegue o bases de datos.

## 6. Actividades realizadas
1. Inspección inicial del directorio `d:\Apps\GoldMonitor` (vacío) y verificación de herramientas disponibles.
2. Inspección de páginas oficiales de GoldAPI.net (`https://goldapi.net/`, `/docs`, `/terms`, `/privacy`) y pruebas controladas en vivo contra `app.goldapi.net` y `api.goldapi.net` con la API Key provista (sin almacenarla en ningún archivo).
3. Inspección de páginas y módulos de tipo de cambio del Banco Central de Bolivia (`https://www.bcb.gob.bo/?q=cotizaciones_tc`, `librerias/indicadores/otras/ultimo.php`, `otras_imprimir2XLS.php`, `dolar/periodos.php`, `dolar/anual.php`, `/tiposDeCambioHistorico/xls.php`).
4. Validación matemática en Python `Decimal` con datos reales observados (`3724.855 USD/oz` y `12.03 BOB/USD`).
5. Inicialización de repositorio Git (`git init -b main`) y redacción de documentación técnica de Fase 0 en `docs/`.

## 7. Archivos creados
- `.gitignore`
- `docs/decisions/001-goldapi-verification.md`
- `docs/decisions/002-bcb-exchange-rate.md`
- `docs/decisions/003-project-structure-and-stack.md`
- `docs/architecture/01-system-architecture.md`
- `docs/architecture/02-multitenant-rls-security.md`
- `docs/database/01-conceptual-er-model.md`
- `docs/testing/01-math-and-verification-spec.md`
- `docs/phases/FASE-0-INFORME.md`

## 8. Archivos modificados
Ninguno (proyecto nuevo).

## 9. Comandos ejecutados
- Inspección de workspace, herramientas y versiones (`Get-ChildItem`, `Get-Command`, `python --version`, `node --version`, `npm --version`, `docker --version`).
- Consultas HTTP de solo lectura a `goldapi.net`, `app.goldapi.net`, `api.goldapi.net` y `www.bcb.gob.bo` + `Resolve-DnsName`.
- `git init -b main`.
- Script efímero en Python `Decimal` para cálculo de vectores matemáticos de referencia.

## 10. Resultados de pruebas
- **Verificación matemática `Decimal`:** `VERIFICADO` (ej. `3724.855 / 31.1034768 * 12.03 = 1440.6751... BOB/g` para 24K).
- **GoldAPI.net Spot en vivo:** `PARCIALMENTE VERIFICADO` (funciona en `GET https://app.goldapi.net/api/price/XAU/USD` con header `x-api-key`, distinto a la documentación).
- **GoldAPI.net Histórico:** `FALLIDO` (`api.goldapi.net` no resuelve DNS; `/api/historical/...` y `/api/v1/historical/...` devuelven HTTP 500).
- **GoldAPI.net Términos/Licencia SaaS:** `NO VERIFICADO / BLOQUEADO LEGAL` (`/terms` y `/privacy` están vacíos en la web).
- **BCB TCO Oficial en vivo:** `VERIFICADO` (`12.03 Bs/USD` al `2026-12-03` en `ultimo.php` y XLS exportable).

## 11. Evidencias
- GoldAPI.net HTTP 200 en `https://app.goldapi.net/api/price/XAU/USD` (header `x-api-key`): `{"symbol":"XAUUSD","metal":"gold","currency":"USD","bid":3724.78,"ask":3724.93,"price":3724.855,"high":3747.62,"low":3637.73,"exchange":"exchangerate"}`.
- GoldAPI.net discrepancias: HTTP 500 en `https://app.goldapi.net/price/XAU/USD`, HTTP 403 con `?x-api-key=` en `/api/price/XAU/USD`, ausencia de `ch`, `chp` y `timestamp` en el JSON.
- BCB `https://www.bcb.gob.bo/librerias/indicadores/otras/ultimo.php`: Tabla No. 227-26 del `3 de Diciembre 2026`, `TCO = 12.03 Bs/USD`; `dolar/periodos.php` confirma que desde el `27 de junio de 2026` solo publica TCO.

## 12. Incidencias (Reglas de Detención §18 activadas para decisión)
1. **Discrepancia crítica documentación vs. realidad en GoldAPI.net:** ruta real `/api/price/XAU/USD`, auth solo por header `x-api-key`, ausencia de `ch`, `chp` y `timestamp`, y endpoint histórico caído/inexistente.
2. **Cuota Plan Gratuito vs. D06:** 100 req/mes incompatibles con polling cada 15 minutos (~2,880 req/mes). En desarrollo se mitigará con fixtures y `SCHEDULER_ENABLED=false` por defecto, pero producción requiere plan pago.
3. **Términos legales vacíos en `goldapi.net/terms`:** imposibilidad de verificar contractualmente la redistribución SaaS multiempresa desde su sitio web.

## 13. Riesgos pendientes
- **Legal/Comercial:** Validación escrita con GoldAPI.net sobre uso en SaaS multiempresa (o evaluación de proveedor alternativo aprovechando la interfaz desacoplada).
- **Operativo BCB:** Fragilidad inherente al parseo HTML/XLS de Drupal 7/PHP en `bcb.gob.bo` (mitigado con respaldo manual administrado).
- **Entorno Python:** Diferencia entre `Python 3.14.4` local y `Python 3.12` recomendado para Docker/Railway.

## 14. Cumplimiento de criterios
- **Completadas:**
  - Investigación de GoldAPI.net y BCB con evidencia real.
  - Identificación y documentación de discrepancias, costos y vacíos legales.
  - Validación de fórmulas `Decimal`.
  - Diseño arquitectónico, modelo de datos conceptual, estrategia RLS multi-tenant y justificación de estructura.
- **Pendientes / Bloqueadas para producción (requieren decisión antes o durante FASE 2/7):**
  - Confirmación de licencia SaaS de GoldAPI.net y plan de pago para cubrir frecuencia de 15 minutos.

## 15. Dictamen final
**FASE 0 COMPLETADA CON OBSERVACIONES Y PUNTOS DE DECISIÓN.**  
La arquitectura, el modelo multiempresa con RLS, la matemática en `Decimal` y la estructura del proyecto quedan validados y documentados. No obstante, conforme a la **Sección 18 (Reglas de Detención)**, se informan explícitamente las discrepancias reales de GoldAPI.net (campos `ch`/`chp`/`timestamp` ausentes, histórico no disponible, términos vacíos y límite de 100 llamadas/mes en Plan Gratuito) antes de continuar.

## 16. Próxima fase recomendada
**FASE 1 — Infraestructura y fundamentos** (estructura de proyecto, Docker + PostgreSQL 16 local, SQLAlchemy 2.0, Alembic con migración inicial global + multi-tenant + RLS, Argon2id, JWT, pruebas negativas de aislamiento entre tenants), la cual **no depende** del consumo de cuota de GoldAPI y nos permite validar toda la base segura mientras ApoloDigital resuelve la consulta comercial con GoldAPI.net.
