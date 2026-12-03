# Modelo Conceptual de Datos (ER) — ApoloDigital Gold Monitor

**Versión:** 1.0 (Fase 0)  
**Motor:** PostgreSQL 16 (`NUMERIC` para dinero/factores, `TIMESTAMPTZ` UTC, `UUID` PK)

---

## 1. Principios de Diseño de Datos

1. **Prohibido `FLOAT` / `DOUBLE PRECISION` para montos o tasas:** Todo valor monetario, precio, pureza y tipo de cambio usa `NUMERIC(p, s)` con precisión suficiente para no perder exactitud intermedia.
2. **Inmutabilidad histórica:** Prohibido `DELETE` físico sobre `market_quotes`, `market_quote_fetches`, `official_exchange_rates`, `tenant_simulations` y `tenant_audit_logs`.
3. **Timestamps UTC:** Todas las fechas de auditoría y eventos usan `TIMESTAMPTZ` almacenado en UTC.
4. **Claves compuestas para relaciones privadas:** Todas las tablas privadas exponen `UNIQUE (tenant_id, id)` para permitir FKs compuestas `(tenant_id, fk_id)`.

---

## 2. Entidades Globales (Sin `tenant_id`)

| Tabla | Columnas clave y tipos | Restricciones e Índices |
|---|---|---|
| `providers` | `id (UUID PK)`, `code (VARCHAR UNIQUE: 'goldapi', 'bcb')`, `name`, `base_url`, `is_active (BOOLEAN)`, `monthly_quota_limit (INT NULL)`, `created_at (TIMESTAMPTZ)` | `UNIQUE (code)` |
| `market_quote_fetches` | `id (UUID PK)`, `provider_id (UUID FK)`, `bucket_utc (TIMESTAMPTZ)`, `status (VARCHAR: SUCCESS_NEW, SUCCESS_UNCHANGED, FAILED, RATE_LIMITED, QUOTA_BLOCKED)`, `http_status (INT NULL)`, `latency_ms (INT NULL)`, `error_message (TEXT NULL)`, `raw_payload (JSONB NULL)`, `fetched_at_utc (TIMESTAMPTZ)` | `UNIQUE (provider_id, bucket_utc) WHERE status IN ('SUCCESS_NEW', 'SUCCESS_UNCHANGED')` (idempotencia por ventana de 15 min), índice `(fetched_at_utc DESC)` |
| `market_quotes` | `id (UUID PK)`, `provider_id (UUID FK)`, `fetch_id (UUID FK UNIQUE)`, `symbol (VARCHAR: 'XAUUSD')`, `currency (CHAR(3): 'USD')`, `price_oz_usd (NUMERIC(18,6) NOT NULL)`, `bid_oz_usd (NUMERIC(18,6) NULL)`, `ask_oz_usd (NUMERIC(18,6) NULL)`, `high_oz_usd (NUMERIC(18,6) NULL)`, `low_oz_usd (NUMERIC(18,6) NULL)`, `change_abs_usd (NUMERIC(18,6) NULL)`, `change_pct (NUMERIC(10,4) NULL)`, `change_source (VARCHAR: 'PROVIDER' \| 'COMPUTED_INTERNAL')`, `provider_http_date_utc (TIMESTAMPTZ NULL)`, `captured_at_utc (TIMESTAMPTZ NOT NULL)` | `CHECK (price_oz_usd > 0)`, `CHECK (bid_oz_usd IS NULL OR bid_oz_usd > 0)`, `CHECK (ask_oz_usd IS NULL OR ask_oz_usd > 0)`, índice `(symbol, captured_at_utc DESC)` |
| `official_exchange_rates` | `id (UUID PK)`, `source_code (VARCHAR: 'BCB')`, `currency_pair (VARCHAR: 'USD_BOB')`, `effective_date (DATE NOT NULL)`, `official_rate (NUMERIC(12,6) NOT NULL)`, `buy_rate (NUMERIC(12,6) NULL)`, `sell_rate (NUMERIC(12,6) NULL)`, `table_number (VARCHAR NULL)`, `ingestion_method (VARCHAR: 'AUTO_BCB' \| 'MANUAL_ADMIN')`, `captured_at_utc (TIMESTAMPTZ NOT NULL)` | `UNIQUE (source_code, currency_pair, effective_date)`, `CHECK (official_rate > 0)`, índice `(effective_date DESC)` |
| `purity_catalog` | `id (UUID PK)`, `karat_code (VARCHAR UNIQUE: '24K','22K','18K','14K','10K')`, `label (VARCHAR)`, `theoretical_factor (NUMERIC(6,4) NOT NULL)`, `sort_order (INT)` | `CHECK (theoretical_factor > 0 AND theoretical_factor <= 1)` |
| `users` | `id (UUID PK)`, `email (VARCHAR UNIQUE NOT NULL)`, `password_hash (TEXT NOT NULL)`, `full_name (VARCHAR NOT NULL)`, `is_active (BOOLEAN NOT NULL)`, `is_platform_admin (BOOLEAN NOT NULL DEFAULT false)`, `created_at (TIMESTAMPTZ)`, `updated_at (TIMESTAMPTZ)` | `UNIQUE (lower(email))` |

---

## 3. Entidades Privadas por Empresa (`tenant_id UUID NOT NULL` + RLS)

| Tabla | Columnas clave y tipos | Claves, FKs Compuestas y Reglas |
|---|---|---|
| `tenants` | `id (UUID PK)`, `slug (VARCHAR UNIQUE)`, `legal_name (VARCHAR)`, `commercial_name (VARCHAR)`, `city_focus (VARCHAR: 'La Paz', 'Apolo', 'Otro')`, `is_active (BOOLEAN)`, `created_at (TIMESTAMPTZ)` | RLS habilitado (`id = current_tenant_id`) |
| `tenant_users` | `id (UUID PK)`, `tenant_id (UUID FK -> tenants.id)`, `user_id (UUID FK -> users.id)`, `role (VARCHAR: OWNER, ADMIN, ANALYST, VIEWER)`, `is_active (BOOLEAN)`, `created_at (TIMESTAMPTZ)` | `UNIQUE (tenant_id, user_id)`, `UNIQUE (tenant_id, id)` |
| `tenant_exchange_rates` | `id (UUID PK)`, `tenant_id (UUID FK)`, `rate_type (VARCHAR: REFERENTIAL, MANUAL_TENANT, CUSTOM_COMPANY)`, `label (VARCHAR)`, `rate_bob_per_usd (NUMERIC(12,6) NOT NULL)`, `spread_pct (NUMERIC(8,4) NULL)`, `effective_from_utc (TIMESTAMPTZ NOT NULL)`, `effective_to_utc (TIMESTAMPTZ NULL)`, `is_active (BOOLEAN NOT NULL)`, `created_by_user_id (UUID FK -> users.id)`, `created_at (TIMESTAMPTZ)` | `UNIQUE (tenant_id, id)`, `CHECK (rate_bob_per_usd > 0)`, índice `(tenant_id, is_active, effective_from_utc DESC)` |
| `tenant_pricing_settings` | `id (UUID PK)`, `tenant_id (UUID FK UNIQUE)`, `default_exchange_rate_mode (VARCHAR: OFFICIAL_BCB, MANUAL_TENANT, CUSTOM_COMPANY, REFERENTIAL)`, `active_tenant_exchange_rate_id (UUID NULL)`, `default_margin_buy_pct (NUMERIC(8,4) DEFAULT 0)`, `default_margin_sell_pct (NUMERIC(8,4) DEFAULT 0)`, `display_decimals_bob (SMALLINT DEFAULT 2)`, `updated_by_user_id (UUID FK)`, `updated_at (TIMESTAMPTZ)` | FK compuesta `(tenant_id, active_tenant_exchange_rate_id) -> tenant_exchange_rates(tenant_id, id)` |
| `tenant_alert_rules` | `id (UUID PK)`, `tenant_id (UUID FK)`, `name (VARCHAR)`, `rule_type (VARCHAR: TARGET_PRICE, PERCENT_CHANGE, ABSOLUTE_CHANGE, UPPER_THRESHOLD, LOWER_THRESHOLD, STALE_DATA, FETCH_FAILURE)`, `metric_unit (VARCHAR: USD_OZ, BOB_GRAM)`, `purity_factor (NUMERIC(6,4) NULL)`, `threshold_value (NUMERIC(18,6) NOT NULL)`, `hysteresis_value (NUMERIC(18,6) DEFAULT 0)`, `cooldown_minutes (INT DEFAULT 60)`, `trigger_state (VARCHAR: ARMED, TRIGGERED)`, `is_enabled (BOOLEAN DEFAULT true)`, `last_triggered_at_utc (TIMESTAMPTZ NULL)`, `created_by_user_id (UUID FK)`, `created_at (TIMESTAMPTZ)` | `UNIQUE (tenant_id, id)`, índice `(tenant_id, is_enabled)` |
| `tenant_alert_events` | `id (UUID PK)`, `tenant_id (UUID FK)`, `rule_id (UUID NOT NULL)`, `market_quote_id (UUID NULL FK -> market_quotes.id)`, `triggered_value (NUMERIC(18,6) NOT NULL)`, `message (TEXT NOT NULL)`, `triggered_at_utc (TIMESTAMPTZ NOT NULL)`, `is_read (BOOLEAN NOT NULL DEFAULT false)`, `read_at_utc (TIMESTAMPTZ NULL)`, `read_by_user_id (UUID NULL FK -> users.id)` | FK compuesta `(tenant_id, rule_id) -> tenant_alert_rules(tenant_id, id)`, índice `(tenant_id, is_read, triggered_at_utc DESC)` |
| `tenant_simulations` | `id (UUID PK)`, `tenant_id (UUID FK)`, `created_by_user_id (UUID FK)`, `operation_side (VARCHAR: BUY, SELL)`, `city_context (VARCHAR: LA_PAZ, APOLO, OTHER)`, `weight_grams (NUMERIC(14,4) NOT NULL)`, `karat_code (VARCHAR NULL)`, `purity_factor_used (NUMERIC(6,4) NOT NULL)`, `purity_source (VARCHAR: THEORETICAL, MEASURED)`, `market_quote_id (UUID FK -> market_quotes.id)`, `spot_oz_usd (NUMERIC(18,6) NOT NULL)`, `exchange_rate_type (VARCHAR NOT NULL)`, `exchange_rate_used (NUMERIC(12,6) NOT NULL)`, `official_exchange_rate_id (UUID NULL FK)`, `tenant_exchange_rate_id (UUID NULL)`, `theoretical_gram_bob (NUMERIC(18,6) NOT NULL)`, `pure_equivalent_grams (NUMERIC(14,6) NOT NULL)`, `margin_pct (NUMERIC(8,4) NOT NULL DEFAULT 0)`, `total_bob (NUMERIC(18,2) NOT NULL)`, `notes (TEXT NULL)`, `created_at_utc (TIMESTAMPTZ NOT NULL)` | FK compuesta `(tenant_id, tenant_exchange_rate_id) -> tenant_exchange_rates(tenant_id, id)`, `CHECK (weight_grams > 0)`, `CHECK (purity_factor_used > 0 AND purity_factor_used <= 1)` |
| `tenant_audit_logs` | `id (UUID PK)`, `tenant_id (UUID FK)`, `actor_user_id (UUID NULL FK -> users.id)`, `action (VARCHAR NOT NULL)`, `entity_type (VARCHAR NOT NULL)`, `entity_id (UUID NULL)`, `before_state (JSONB NULL)`, `after_state (JSONB NULL)`, `ip_address (INET NULL)`, `created_at_utc (TIMESTAMPTZ NOT NULL)` | Índice `(tenant_id, created_at_utc DESC)` |

---

## 4. Diagrama Conceptual de Relaciones

```mermaid
erDiagram
    PROVIDERS ||--o{ MARKET_QUOTE_FETCHES : executes
    MARKET_QUOTE_FETCHES ||--o| MARKET_QUOTES : produces
    TENANTS ||--o{ TENANT_USERS : has
    USERS ||--o{ TENANT_USERS : belongs_to
    TENANTS ||--o{ TENANT_EXCHANGE_RATES : configures
    TENANTS ||--|| TENANT_PRICING_SETTINGS : owns
    TENANTS ||--o{ TENANT_ALERT_RULES : defines
    TENANT_ALERT_RULES ||--o{ TENANT_ALERT_EVENTS : fires
    MARKET_QUOTES ||--o{ TENANT_ALERT_EVENTS : references
    TENANTS ||--o{ TENANT_SIMULATIONS : stores
    MARKET_QUOTES ||--o{ TENANT_SIMULATIONS : snapshots
    OFFICIAL_EXCHANGE_RATES ||--o{ TENANT_SIMULATIONS : snapshots
    TENANTS ||--o{ TENANT_AUDIT_LOGS : records
```
