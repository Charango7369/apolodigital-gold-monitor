# Especificación Matemática y Estrategia de Pruebas (Fase 0)

**Versión:** 1.0  
**Fecha:** 2026-12-03

---

## 1. Reglas Matemáticas Exactas (`Decimal` / `NUMERIC`)

- **Constante de conversión:** `TROY_OUNCE_GRAMS = Decimal("31.1034768")`
- **Prohibición:** Nunca usar `float` binario en dominio, cálculos monetarios o persistencia.
- **Precisión interna vs. presentación:** Todas las operaciones intermedias mantienen precisión `Decimal` completa (contexto estándar de Python `Decimal`, 28 dígitos significativos) y almacenamiento en `NUMERIC(18, 6)` o `NUMERIC(12, 6)`. El redondeo (`ROUND_HALF_UP`) se aplica **únicamente** al serializar resultados de presentación (`2` decimales para BOB/USD estándar o `4` para precios unitarios de alta precisión cuando aplique).

### Fórmulas formales

1. **Precio gramo USD (oro fino 24K):**
   $$
   P_{\text{gramo, USD}} = \frac{P_{\text{onza, USD}}}{31.1034768}
   $$
2. **Precio gramo BOB (oro fino 24K):**
   $$
   P_{\text{gramo, BOB}} = P_{\text{gramo, USD}} \times TC_{\text{BOB/USD}}
   $$
3. **Precio por quilataje / pureza:**
   $$
   P_{K, \text{BOB}} = P_{\text{gramo, BOB}} \times \text{PUREZA}
   $$
   Donde `PUREZA` es:
   - Pureza medida explícita (`0 < PUREZA <= 1.0000`, reemplaza al factor teórico cuando es provista), o
   - Factor teórico del catálogo:
     - `24K`: `1.0000`
     - `22K`: `0.9167`
     - `18K`: `0.7500`
     - `14K`: `0.5833`
     - `10K`: `0.4167`

---

## 2. Vectores de Prueba Verificados con Datos Reales del 2026-12-03

Usando los valores reales capturados en Fase 0:
- `spot_oz_usd = Decimal("3724.855")` (GoldAPI.net `2026-12-03T11:39:59Z`)
- `tc_bob = Decimal("12.03")` (BCB Tabla No. 227-26, `2026-12-03`)

Resultados verificados mediante ejecución directa en Python `Decimal` (`ROUND_HALF_UP`):

| Concepto | Valor exacto interno (28 dígitos) | 4 decimales | 2 decimales (presentación) |
|---|---|---|---|
| Gramo 24K (USD/g) | `119.7568691098867763876480844` | `119.7569` | `119.76` |
| Gramo 24K (`1.0000`) (BOB/g) | `1440.675135391937919943406455` | `1440.6751` | `1440.68` |
| Gramo 22K (`0.9167`) (BOB/g) | `1320.666896613789491212120697` | `1320.6669` | `1320.67` |
| Gramo 18K (`0.7500`) (BOB/g) | `1080.506351543953439957554841` | `1080.5064` | `1080.51` |
| Gramo 14K (`0.5833`) (BOB/g) | `840.3458064741173887029889852` | `840.3458` | `840.35` |
| Gramo 10K (`0.4167`) (BOB/g) | `600.3293289178205312404174698` | `600.3293` | `600.33` |
| Pureza medida (`0.8950`) (BOB/g) | `1289.404246175784438349348777` | `1289.4042` | `1289.40` |

*(Nota: Los cálculos completos de los ejemplos con Bid `3724.78` y Ask `3724.93` seguirán exactamente la misma función pura en Fase 3).*

---

## 3. Matriz de Pruebas Obligatorias (10 Categorías)

1. **Unitarias:** Fórmulas `Decimal`, redondeo solo al final, reemplazo de factor teórico por pureza medida, cálculo interno de `ch`/`chp`, máquina de estados de rearme de alertas.
2. **Integración:** Endpoints FastAPI + PostgreSQL real (sin SQLite para evitar ocultar diferencias de `NUMERIC` y RLS).
3. **Contratos de API:** Validación de contratos Pydantic/OpenAPI y fixtures grabados de GoldAPI/BCB.
4. **Base de datos:** Constraints `CHECK`, FKs compuestas, inmutabilidad de histórico.
5. **Migraciones:** `alembic upgrade head` y `alembic downgrade` seguro en DB limpia en CI/Docker.
6. **Seguridad:** Hashing Argon2id, expiración/firma JWT, rechazo de privilegios insuficientes (RBAC).
7. **Multi-tenant:** Pruebas negativas cruzadas Tenant A ↔ Tenant B, conexión de pool reutilizada, ausencia de `app.current_tenant_id` (fail-closed).
8. **Recuperación ante fallos:** Caída/HTTP 500/429 de GoldAPI conservando última cotización y marcando `STALE`; bloqueo de ejecuciones duplicadas; recuperación de scheduler tras reinicio.
9. **Frontend:** Renderizado de estados de carga/error, badge visible de dato obsoleto, indicador de tipo de cambio aplicado, protección de rutas.
10. **Regresión:** Ejecución completa de suite antes de cerrar cada fase.
