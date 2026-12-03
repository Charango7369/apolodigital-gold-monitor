# Decisión y Verificación 001: Proveedor Internacional GoldAPI.net

**Fecha de verificación:** 2026-12-03  
**Decisión de negocio vinculante:** D01 (Proveedor internacional: GoldAPI.net) y D06 (Actualización cada 15 minutos)  
**Estado global:** `PARCIALMENTE VERIFICADO` (API Spot verificada en vivo con discrepancias críticas; Endpoint histórico fallido; Términos legales sin contenido publicado)

---

## 1. Resumen Ejecutivo

Se realizó la inspección de la documentación oficial pública de GoldAPI.net (`https://goldapi.net/`, `https://goldapi.net/docs`, `https://goldapi.net/terms`, `https://goldapi.net/privacy`) y pruebas controladas en vivo contra los servidores de `app.goldapi.net` y `api.goldapi.net` usando una clave de Plan Gratuito.

**Hallazgo principal:** Existe una **discrepancia importante entre la documentación oficial de GoldAPI.net y el comportamiento real en producción**, además de vacíos en el endpoint histórico y en los términos legales publicados.

---

## 2. Comparación: Documentación Oficial vs. Comportamiento Real Verificado

| Aspecto | Documentado en `goldapi.net/docs` | Comportamiento real verificado (2026-12-03) | Estado |
|---|---|---|---|
| URL Spot (XAU/USD) | `GET https://app.goldapi.net/price/XAU/USD?x-api-key=KEY` | Devuelve **HTTP 500** (`No static resource price/XAU/USD`). La URL funcional real es `GET https://app.goldapi.net/api/price/XAU/USD`. | `VERIFICADO (DISCREPANCIA)` |
| Autenticación | Query parameter `?x-api-key=YOUR_API_KEY` | Query parameter devuelve **HTTP 403 Forbidden**. Solo funciona enviando el **header HTTP** `x-api-key: <API_KEY>`. | `VERIFICADO (DISCREPANCIA)` |
| Campo `price` (Spot) | Presente (ej. `2350.75`) | Presente (`3724.855`). | `VERIFICADO` |
| Campos `bid` y `ask` | Presentes | Presentes (`bid: 3724.78`, `ask: 3724.93`). | `VERIFICADO` |
| Campos extra reales | No documentados en ejemplo Spot | Presentes: `symbol` (`"XAUUSD"`), `high` (`3747.62`), `low` (`3637.73`), `exchange` (`"exchangerate"`). `metal` viene como `"gold"` (no `"XAU"`). | `VERIFICADO` |
| Campos `ch` y `chp` (variación) | Documentados en ejemplo JSON | **Ausentes** en la respuesta real de `/api/price/XAU/USD`. | `VERIFICADO (AUSENTE)` |
| Campo `timestamp` | Documentado en ejemplo JSON | **Ausente** en el cuerpo JSON (solo viene header HTTP `Date` de respuesta). | `VERIFICADO (AUSENTE)` |
| Endpoint histórico | `GET https://api.goldapi.net/v1/historical/XAU/USD/YYYY-MM-DD` | `api.goldapi.net` **no resuelve en DNS**. `/api/historical/...` y `/api/v1/historical/...` en `app.goldapi.net` devuelven **HTTP 500** (`No static resource`). | `FALLIDO / NO DISPONIBLE` |
| Headers de cuota (`X-RateLimit-*`) | No especificados | No se devuelven headers de cuota restante en la respuesta HTTP 200. | `VERIFICADO` |
| Términos y Condiciones | Enlace a `https://goldapi.net/terms` | Página HTTP 200 con texto: `"No Terms & Conditions content found. Last updated: N/A"`. Igual situación en `/privacy`. | `NO VERIFICADO / BLOQUEADO LEGAL` |

---

## 3. Evidencia Real Observada (Clave Redactada)

- **Petición funcional verificada:** `GET https://app.goldapi.net/api/price/XAU/USD` con header `x-api-key: ***`
- **Respuesta HTTP:** `200 OK`, `Content-Type: application/json`, `Date: Thu, 03 Dec 2026 11:39:59 GMT`
- **Cuerpo JSON observado:**
  ```json
  {"symbol":"XAUUSD","metal":"gold","currency":"USD","bid":3724.78,"ask":3724.93,"price":3724.855,"high":3747.62,"low":3637.73,"exchange":"exchangerate"}
  ```
- **Peticiones fallidas documentadas:**
  - `GET https://app.goldapi.net/price/XAU/USD?x-api-key=***` → `HTTP 500` (`No static resource price/XAU/USD`)
  - `GET https://app.goldapi.net/api/price/XAU/USD?x-api-key=***` → `HTTP 403 Forbidden`
  - `GET https://api.goldapi.net/v1/historical/XAU/USD/2026-12-01` → Error DNS (`No se puede resolver el nombre remoto: 'api.goldapi.net'`)
  - `GET https://app.goldapi.net/api/historical/XAU/USD/2026-12-01` (header `x-api-key`) → `HTTP 500`

---

## 4. Análisis de Costos, Cuotas y Plan Gratuito vs. D06

Planes publicados en `https://goldapi.net/`:
- **Free (`$0/mes`):** `100 API calls / month`, soporte por email.
- **Pro (`$9/mes`):** `Unlimited API calls`, `Single domain configuration`, soporte por email.

**Impacto matemático sobre la Decisión D06 (actualización cada 15 minutos):**
- 1 consulta cada 15 minutos = `4/hora × 24 horas = 96 consultas/día`.
- En 30 días = **2,880 consultas/mes** (31 días = **2,976 consultas/mes**).
- Incluso restringido a horario de mercado Lunes-Viernes 24h ≈ 2,112 consultas/mes.
- **Conclusión técnica:** El **Plan Gratuito (100 consultas/mes)** se agotaría en **~25 horas** de operación continua a 15 minutos. Solo es viable para desarrollo controlado (con mocks/fixtures y disparos manuales o intervalos de prueba) antes de pasar al plan pago.

---

## 5. Análisis de Licencia y Redistribución SaaS

1. `https://goldapi.net/terms` no publica texto de licencia (`No Terms & Conditions content found`).
2. La página principal indica para el plan Pro `"Single domain configuration"`, y la sección de casos de uso lista plataformas de análisis y aplicaciones móviles.
3. **Implicación según Regla de Detención (§18):** No es posible certificar documentalmente desde la web si el uso en un SaaS multiempresa con múltiples dominios/subdominios o clientes B2B está cubierto por el plan Pro o requiere acuerdo personalizado.
4. **Mitigación técnica obligatoria:**
   - El backend será el único consumidor autenticado de GoldAPI.net (nunca el frontend ni por tenant).
   - Se implementará una interfaz desacoplada (`GoldQuoteProvider`) para poder sustituir o complementar el proveedor sin alterar el dominio ni la base de datos.
   - Antes de despliegue a producción comercial multiempresa, ApoloDigital debe obtener confirmación escrita de `support@goldapi.net` sobre licencia SaaS multiempresa.

---

## 6. Decisiones Técnicas Derivadas para FASE 2

1. **Endpoint y autenticación configurables por entorno:** `GOLDAPI_BASE_URL=https://app.goldapi.net`, ruta `/api/price/{metal}/{currency}`, autenticación por header `x-api-key`.
2. **Derivación interna de campos faltantes:**
   - `ch` (variación absoluta) y `chp` (variación porcentual): calculados en nuestra capa de servicio respecto a la cotización de referencia anterior (cierre diario previo / ventana 24h en `market_quotes`), etiquetando claramente su origen como calculado internamente (`computed_from_history`).
   - `provider_timestamp_utc`: como el JSON carece de `timestamp`, se registrará `http_date_utc` (extraído del header HTTP `Date` cuando esté presente) y `fetched_at_utc` del servidor.
3. **Histórico:** Al no existir endpoint histórico funcional en GoldAPI.net, el histórico se construirá de forma acumulativa e inmutable en `market_quotes` desde las capturas del scheduler.
4. **Control estricto de cuota en desarrollo:** En pruebas unitarias/integración se usarán fixtures grabados del JSON real; en desarrollo el scheduler estará desactivado por defecto o gobernado por `SCHEDULER_ENABLED` y `GOLDAPI_MONTHLY_QUOTA_LIMIT`.
