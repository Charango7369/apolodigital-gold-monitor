-- Script idempotente para promover un usuario existente a SuperAdmin de plataforma
-- Uso: reemplazar 'edwinjrivero@gmail.com' por el correo objetivo antes de ejecutar.

BEGIN;

-- 1. Verificación previa
SELECT id, email, full_name, is_active, is_platform_admin
FROM users
WHERE lower(email) = lower('edwinjrivero@gmail.com');

-- 2. Promoción idempotente
UPDATE users
SET is_platform_admin = true,
    updated_at = now()
WHERE lower(email) = lower('edwinjrivero@gmail.com')
  AND is_platform_admin IS DISTINCT FROM true;

-- 3. Verificación posterior
SELECT id, email, full_name, is_active, is_platform_admin
FROM users
WHERE lower(email) = lower('edwinjrivero@gmail.com');

COMMIT;
