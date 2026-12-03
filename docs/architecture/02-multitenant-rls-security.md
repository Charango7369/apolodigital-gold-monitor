# Arquitectura de Seguridad y Aislamiento Multi-Tenant (PostgreSQL RLS)

**Versión:** 1.0 (Fase 0)  
**Fecha:** 2026-12-03

---

## 1. Modelo de Aislamiento de Datos

La base de datos separa estrictamente dos dominios desde la migración `0001`:

### A. Entidades Globales (sin `tenant_id`)
- `providers`
- `market_quotes`
- `market_quote_fetches`
- `official_exchange_rates`
- `purity_catalog`
- `users` (identidades de usuario globales; la pertenencia y permisos viven en `tenant_users`)

### B. Entidades Privadas por Empresa (`tenant_id UUID NOT NULL`)
- `tenants`
- `tenant_users`
- `tenant_exchange_rates`
- `tenant_pricing_settings`
- `tenant_alert_rules`
- `tenant_alert_events`
- `tenant_simulations`
- `tenant_audit_logs`

---

## 2. Reglas Obligatorias de Defensa en Profundidad

El aislamiento multi-tenant **no depende de una única capa**, sino de **cuatro barreras independientes**:

### Barrera 1: Resolución de Tenant en Backend (Nunca confiar en el Frontend)
- El JWT de acceso emitido tras autenticación (o tras selección explícita de empresa verificada contra `tenant_users`) contiene `sub` (`user_id`), `tid` (`tenant_id` activo) y `role`.
- Si un usuario pertenece a múltiples empresas, el cambio de empresa activa ocurre mediante un endpoint autenticado (`POST /api/v1/auth/switch-tenant`) que verifica membresía activa (`is_active = true`) en `tenant_users` antes de emitir un nuevo token acotado a ese `tenant_id`.
- Cualquier parámetro `tenant_id` enviado en query/body por el frontend es **ignorado** en rutas operativas o rechazado si no coincide con el contexto autenticado.

### Barrera 2: Claves Foráneas Compuestas (`(tenant_id, id)`)
- Toda tabla privada que referencia a otra tabla privada utiliza **clave foránea compuesta** que incluye `tenant_id`.
- Ejemplo: `tenant_alert_events` tiene `(tenant_id, rule_id)` referenciando `UNIQUE (tenant_id, id)` en `tenant_alert_rules`.
- **Efecto:** Incluso si ocurriera un bug en Python o se deshabilitara RLS por error en un script, PostgreSQL **hace físicamente imposible** enlazar un evento del Tenant A con una regla del Tenant B.

### Barrera 3: PostgreSQL Row Level Security (RLS)
- En todas las tablas privadas se ejecutará desde la primera migración:
  ```sql
  ALTER TABLE <tabla_privada> ENABLE ROW LEVEL SECURITY;
  ALTER TABLE <tabla_privada> FORCE ROW LEVEL SECURITY;
  ```
  *(Importante: `FORCE ROW LEVEL SECURITY` asegura que incluso el rol propietario de la tabla en la aplicación quede sujeto a RLS; el rol de la aplicación en runtime **no debe ser superuser** ni `BYPASSRLS`).*
- Política estándar por tabla privada:
  ```sql
  CREATE POLICY tenant_isolation_select ON <tabla_privada>
    FOR SELECT
    USING (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid);

  CREATE POLICY tenant_isolation_insert ON <tabla_privada>
    FOR INSERT
    WITH CHECK (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid);

  CREATE POLICY tenant_isolation_update ON <tabla_privada>
    FOR UPDATE
    USING (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid)
    WITH CHECK (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid);

  CREATE POLICY tenant_isolation_delete ON <tabla_privada>
    FOR DELETE
    USING (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid);
  ```
- **Fail-closed por defecto:** Si `app.current_tenant_id` no está establecido o está vacío (`''`), `NULLIF(..., '')::uuid` evalúa a `NULL`, y en SQL `tenant_id = NULL` es `UNKNOWN` (falso), bloqueando **toda** lectura y escritura.

### Barrera 4: Contexto de Transacción Seguro ante Connection Pooling
Para evitar **contexto residual** en conexiones reutilizadas del pool de SQLAlchemy:
1. **Nunca usar `SET app.current_tenant_id = ...` a nivel de sesión.**
2. Usar exclusivamente `SELECT set_config('app.current_tenant_id', :tenant_id, true)` (**tercer parámetro `is_local = true`**, equivalente a `SET LOCAL`), dentro de una transacción explícita (`async with session.begin()` / `with session.begin()`).
3. El contexto local **expira automáticamente al hacer `COMMIT` o `ROLLBACK`** al devolver la conexión al pool.
4. Adicionalmente, en el evento de `checkout`/`checkin` del pool (o al iniciar transacción sin tenant), resetear explícitamente `RESET app.current_tenant_id` como medida defensiva adicional.
5. Para operaciones de sistema (ej. login inicial leyendo membresías en `tenant_users`, o el worker de alertas iterando empresas activas):
   - El worker abrirá **una transacción independiente por cada `tenant_id`**, aplicando `set_config(..., is_local=true)` para esa empresa antes de leer reglas y escribir eventos.
   - Para autenticación previa a conocer el tenant, se usará una función `SECURITY DEFINER` acotada únicamente a verificar credenciales/membresías o un contexto controlado documentado, sin otorgar `BYPASSRLS` al rol web estándar.

---

## 3. Seguridad de Aplicación y Auditoría

- **Contraseñas:** Hash Argon2id con parámetros recomendados (OWASP) + sal única automática.
- **Secretos:** API Keys de GoldAPI, secreto JWT y credenciales DB exclusivamente en variables de entorno. Nunca en repositorio ni logs.
- **RBAC por empresa:**
  - `OWNER`: administración total de la empresa, usuarios, tasas, reglas, simulaciones, auditoría.
  - `ADMIN`: gestión de usuarios operativos, tasas, reglas y lectura de auditoría.
  - `ANALYST`: creación de simulaciones, reglas de alerta y uso completo de calculadora/dashboard.
  - `VIEWER`: solo lectura de dashboard, histórico, calculadora y alertas.
- **Auditoría inmutable (`tenant_audit_logs`):** Registro de creación/modificación de tasas manuales, reglas de alertas, usuarios, roles y configuraciones de precios, incluyendo `actor_user_id`, `action`, `entity_type`, `entity_id`, `before_json`, `after_json`, `ip_address` y `created_at` UTC.

---

## 4. Plan de Pruebas Negativas Obligatorias (Fase 1+)

1. Intento de `SELECT` en tabla privada sin `app.current_tenant_id` → debe devolver 0 filas (fail-closed).
2. Intento de `SELECT`, `UPDATE`, `DELETE` de recursos del Tenant B con sesión/JWT del Tenant A → HTTP `403`/`404` y 0 filas afectadas en DB.
3. Intento de `INSERT` forjando `tenant_id = Tenant B` dentro de transacción con contexto `Tenant A` → error de política RLS (`new row violates row-level security policy`).
4. Prueba de reutilización de conexión en pool: petición A (Tenant A) seguida inmediatamente en la misma conexión física del pool por petición sin contexto o Tenant B → cero fuga residual.
5. Prueba de FK compuesta: intento de crear `TenantAlertEvent` apuntando a un `rule_id` perteneciente a otro tenant → error de integridad referencial.
