# Arquitectura del Sistema — ApoloDigital Gold Monitor

**Versión:** 1.0 (Fase 0)  
**Fecha:** 2026-12-03

---

## 1. Visión Arquitectónica

ApoloDigital Gold Monitor es una plataforma **SaaS multiempresa (multi-tenant)** compuesta por tres procesos desplegables sobre infraestructura compatible con Docker y Railway:

1. **API Backend (FastAPI):** Sirve autenticación, administración multiempresa, consulta de precios, conversiones, simulaciones, reglas/eventos de alertas y auditoría.
2. **Scheduler / Worker de Ingesta (proceso independiente):** Ejecuta de forma global (una sola vez por ciclo, nunca por tenant) la obtención de cotizaciones internacionales cada 15 minutos, la actualización diaria del BCB y la evaluación de alertas por tenant.
3. **Frontend Web (React + TypeScript + Vite):** Panel operativo para compradores, vendedores y administradores de cada empresa.

---

## 2. Mapa de Módulos Funcionales (M01–M11)

| Código | Módulo | Responsabilidad principal | Capa de datos |
|---|---|---|---|
| **M01** | Cotización internacional | Adaptador desacoplado GoldAPI.net, validación de esquema/rango, detección de datos obsoletos, métricas de disponibilidad. | Global (`providers`, `market_quotes`, `market_quote_fetches`) |
| **M02** | Conversión USD/BOB | Conversión exacta en `Decimal` de oz troy a gramos (`31.1034768`) y USD a BOB según tasa efectiva seleccionada. | Cálculo determinista + snapshots |
| **M03** | Tipos de cambio | Gestión de TCO BCB global + tasas manuales/referenciales/personalizadas por empresa con historial de vigencia. | Global (`official_exchange_rates`) + Privado (`tenant_exchange_rates`) |
| **M04** | Histórico y estadísticas | Series temporales de XAU/USD, variación calculada (`ch`/`chp` internos), promedios móviles, máximos/mínimos, volatilidad de período. | Global + vista convertida por tenant |
| **M05** | Dashboard | Vista unificada de cotización actual, indicador de frescura (`FRESH`/`STALE`/`DEGRADED`), tipo de cambio activo, gráficos y alertas no leídas. | Orquestación de lectura |
| **M06** | Sistema de alertas | Reglas privadas por empresa, evaluación tras cada captura válida o evento de obsolescencia/fallo, histéresis/rearme anti-duplicados y bandeja interna. | Privado (`tenant_alert_rules`, `tenant_alert_events`) |
| **M07** | Calculadora de pureza y quilatajes | Cálculo para `24K`, `22K`, `18K`, `14K`, `10K` y pureza medida personalizada (`0.0001`–`1.0000`). | Global (`purity_catalog`) + Privado (`tenant_pricing_settings`) |
| **M08** | Simulador comercial | Simulaciones de compra/venta en La Paz / Apolo con peso en gramos, pureza medida/teórica, tasa aplicable y márgenes configurables, persistidas para auditoría/consulta. | Privado (`tenant_simulations`) |
| **M09** | Administración multiempresa | Creación/gestión de empresas (`Tenants`), estado activo/suspendido, parámetros comerciales iniciales. | Global admin + Privado |
| **M10** | Usuarios y permisos | Autenticación Argon2id + JWT, membresías de usuarios en una o varias empresas, roles por empresa (`OWNER`, `ADMIN`, `ANALYST`, `VIEWER`). | `users` + `tenant_users` |
| **M11** | Auditoría | Registro inmutable (append-only) de cambios administrativos, configuración de tasas, reglas, simulaciones y accesos sensibles. | Privado (`tenant_audit_logs`) |

---

## 3. Motor Global de Actualización (15 minutos)

### Principios obligatorios
- **Ejecución global única:** Jamás se consulta a GoldAPI por empresa. Un único fetch alimenta a todas las empresas.
- **Control de concurrencia:** Adquisición de `pg_advisory_lock` en PostgreSQL al iniciar el ciclo de fetch; si otro worker ya posee el lock, la ejecución termina limpiamente sin consultar al proveedor.
- **Idempotencia:** Cada ventana de 15 minutos genera una clave de ventana UTC (`bucket_utc`, redondeada al múltiplo de 15 min: `:00`, `:15`, `:30`, `:45`). Si esa ventana ya registró un fetch exitoso, no se vuelve a consumir cuota del proveedor.
- **Reintentos y timeouts:** Timeout explícito en HTTPX (ej. `connect=5s`, `read=10s`), máximo 2 reintentos con backoff exponencial corto únicamente ante errores transitorios (`5xx`, timeout, red), nunca ante `401`/`403`/`429`.
- **Cotización idéntica no es error:** Si GoldAPI devuelve el mismo `price`, `bid`, `ask` que la captura previa (ej. fin de semana/mercado cerrado), se registra en `market_quote_fetches` con estado `SUCCESS_UNCHANGED` y se actualiza la referencia de verificación sin generar falsa alarma.
- **Resiliencia y datos obsoletos (Staleness):**
  - Ante fallo del proveedor, se conserva la última cotización válida en `market_quotes`.
  - La API calcula `age_seconds = now_utc - last_valid_quote.fetched_at_utc`.
  - Si `age_seconds > STALE_THRESHOLD_SECONDS` (por defecto `1800s` = 2 ciclos perdidos, o `2700s` configurable), el sistema marca explícitamente `is_stale = true` y `freshness_status = "STALE"` en cada respuesta y en el frontend. **Nunca** se presenta un dato obsoleto como actual.
- **Control de cuota:** Antes de llamar al proveedor, el worker consulta el conteo de llamadas del mes calendario actual en `market_quote_fetches` contra `GOLDAPI_MONTHLY_QUOTA_LIMIT` (ej. `100` en Plan Gratuito). Si se alcanza el umbral de reserva, suspende llamadas externas y registra alerta de sistema/cuota.

---

## 4. Ciclo de Vida de Alertas Internas (M06)

Tipos soportados:
1. `TARGET_PRICE` (precio objetivo en USD/oz o BOB/g)
2. `PERCENT_CHANGE` (variación porcentual en ventana configurada)
3. `ABSOLUTE_CHANGE` (variación absoluta)
4. `UPPER_THRESHOLD` (umbral superior)
5. `LOWER_THRESHOLD` (umbral inferior)
6. `STALE_DATA` (datos obsoletos detectados)
7. `FETCH_FAILURE` (fallos consecutivos del proveedor)

### Política anti-duplicados y de rearme
Cada regla (`tenant_alert_rules`) mantiene estado de disparo (`trigger_state`: `ARMED` | `TRIGGERED` | `COOLDOWN`):
- Una regla solo dispara un nuevo `TenantAlertEvent` si está en estado `ARMED` y cumple su condición.
- Al disparar, pasa a `TRIGGERED` (y opcionalmente respeta `cooldown_minutes`).
- **Rearme automático con histéresis:** Vuelve a `ARMED` únicamente cuando la condición deja de cumplirse superando un margen de histéresis (o tras cumplir `cooldown_minutes` + retorno fuera de banda), evitando ráfagas de alertas idénticas cada 15 minutos si el precio oscila sobre el umbral.
- Cada evento guarda `tenant_id`, `rule_id`, `market_quote_id`, `triggered_value`, `triggered_at`, `is_read`, `read_at`.
