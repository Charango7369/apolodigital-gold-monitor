# Decisión y Verificación 002: Tipo de Cambio de Bolivia (BCB)

**Fecha de verificación:** 2026-12-03  
**Decisión de negocio vinculante:** D02 (Tipo de cambio oficial y manual configurable), D04 (Mercado Bolivia), D05 (La Paz y Apolo)  
**Estado:** `PARCIALMENTE VERIFICADO` (Fuente oficial verificada en HTML y XLS; sin API JSON oficial estable; requiere parser tolerante + respaldo manual administrado)

---

## 1. Investigación de la Fuente Oficial (Banco Central de Bolivia)

Se inspeccionó directamente el portal institucional `https://www.bcb.gob.bo/`:

1. **Página principal de cotizaciones:** `https://www.bcb.gob.bo/?q=cotizaciones_tc` (HTTP 200).
   - Carga mediante `iframe` los módulos PHP bajo `https://www.bcb.gob.bo/librerias/indicadores/`.
2. **Cotización diaria vigente (HTML):** `https://www.bcb.gob.bo/librerias/indicadores/otras/ultimo.php` (HTTP 200).
   - Evidencia observada el **3 de diciembre de 2026**:
     - `TABLA No. 227-26` — `FECHA DE LA COTIZACIÓN: 3 de Diciembre 2026`
     - `ESTADOS UNIDOS | DÓLAR | USD | Tipo de Cambio Oficial (TCO) (Bs/USD): 12.03`
3. **Exportación diaria Excel / ODS:**
   - `https://www.bcb.gob.bo/librerias/indicadores/otras/otras_imprimir2XLS.php?qdd=03&qmm=12&qaa=2026` → `HTTP 200`, `Content-Type: application/vnd.ms-excel; charset=utf-8` (18,944 bytes).
   - `otras_imprimirODS.php?qdd=DD&qmm=MM&qaa=AAAA`.
4. **Consulta por períodos y cambio metodológico crítico (verificado en `dolar/periodos.php`):**
   - `https://www.bcb.gob.bo/librerias/indicadores/dolar/periodos.php` (`HTTP 200`) publica literalmente:
     > *"Hasta el 26 de junio de 2026 se muestran los tipos de cambio de compra y venta. Desde el 27 de junio de 2026 se muestra solamente el Tipo de Cambio Oficial del dólar Estadounidense registrado en la Tabla de Cotizaciones."*
5. **Series históricas anuales (XLS / PDF):**
   - `https://www.bcb.gob.bo/librerias/indicadores/dolar/anual.php` enlaza a `/tiposDeCambioHistorico/xls.php?anio=2026` (`HTTP 200`, `application/vnd.ms-excel`, 30,208 bytes, series disponibles desde 1940 hasta 2026).

---

## 2. Evaluación de Automatización y Comportamiento de Publicación

- **Disponibilidad de JSON/CSV directo:** En los módulos inspeccionados del BCB (`?q=cotizaciones_tc`), **no existe un endpoint REST/JSON ni CSV puro documentado**. Los canales oficiales automatizables son HTML estructurado (`ultimo.php`) y archivos `.xls` (`otras_imprimir2XLS.php` y `/tiposDeCambioHistorico/xls.php`).
- **Frecuencia y vigencia:** Publicación por día hábil mediante Tabla de Cotizaciones numerada (ej. `TABLA No. 227-26`).
- **Fines de semana y feriados:** El BCB no emite nuevas tablas en días no hábiles; la última cotización oficial válida permanece vigente (`effective_date <= target_date`) hasta la publicación del siguiente día hábil. El sistema **nunca debe asumir error** si en fin de semana/feriado la fecha de la tabla del BCB corresponde al último día hábil, pero sí debe exponer explícitamente `effective_date` y `source_table_no`.
- **Riesgo de cambio de plantilla HTML/XLS:** Como el portal corre sobre Drupal 7 + scripts PHP heredados (`librerias/indicadores/`), una actualización del portal del BCB podría romper el parser automático. Por ello:
  1. La ingesta automática de BCB debe implementarse tras una interfaz desacoplada (`OfficialExchangeRateProvider`) con validación estricta de rango y fecha antes de persistir.
  2. Debe existir registro manual verificado por administrador del sistema (auditable e inmutable por fecha) como contingencia cuando falle la ingesta automática del BCB.

---

## 3. Taxonomía Obligatoria de Tipos de Cambio en GoldMonitor

El sistema distinguirá explícitamente cuatro categorías de tipo de cambio, **sin asumir jamás que el Tipo de Cambio Oficial del BCB representa el costo efectivo de adquisición de dólares en el mercado físico de La Paz o Apolo**:

| Código | Nombre | Alcance | Descripción y Regla de Uso |
|---|---|---|---|
| `OFFICIAL_BCB` | Tipo de Cambio Oficial (BCB) | Global (solo lectura para tenants) | TCO publicado por el BCB (`official_exchange_rates`), con `effective_date`, `buy_rate` (nullable post 2026-06-26), `sell_rate` (nullable post 2026-06-26), `official_rate` (`12.03` al 2026-12-03) y `table_number`. |
| `REFERENTIAL` | Tipo de Cambio Referencial | Global o Tenant | Referencia de mercado informativa declarada explícitamente (si el negocio registra un referente de plaza o indicador adicional). |
| `MANUAL_TENANT` | Tipo de Cambio Manual | Privado por Tenant | Tasa ingresada manualmente por un usuario autorizado de la empresa para operaciones puntuales o períodos operativos propios. |
| `CUSTOM_COMPANY` | Tipo de Cambio Personalizado por Empresa | Privado por Tenant | Tasa configurada por regla comercial de empresa (ej. tasa fija operativa, spread o ajuste sobre oficial/referencial para La Paz o Apolo). |

### Reglas de integridad
1. Toda conversión USD → BOB y toda simulación guardarán **inmutablemente** tanto el valor numérico aplicado (`exchange_rate_used`) como su tipo (`exchange_rate_type`) y referencia de origen (`official_exchange_rate_id` o `tenant_exchange_rate_id`).
2. Si una empresa usa `OFFICIAL_BCB`, cualquier cambio posterior en su preferencia hacia `MANUAL_TENANT` nunca reescribe simulaciones o estadísticas históricas ya emitidas.
3. En la interfaz de usuario se mostrará siempre una etiqueta visible indicando si el cálculo en pantalla usa `TCO BCB` o `Tasa Manual/Personalizada de Empresa`, junto con su fecha de vigencia.
