"""Pruebas negativas de aislamiento multi-tenant, PostgreSQL RLS y pooling."""

from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, ProgrammingError

from app.db.session import build_engine, open_global_session, set_tenant_rls_context
from app.models.global_models import User
from app.security.passwords import hash_password


def _seed_platform_admin(email: str, password: str) -> str:
    with open_global_session() as session:
        user = User(
            email=email,
            password_hash=hash_password(password),
            full_name="Platform Admin",
            is_active=True,
            is_platform_admin=True,
        )
        session.add(user)
        session.flush()
        return str(user.id)


def _login(client: TestClient, email: str, password: str, tenant_id: str | None = None) -> dict:
    payload = {"email": email, "password": password}
    if tenant_id is not None:
        payload["tenant_id"] = tenant_id
    resp = client.post("/api/v1/auth/login", json=payload)
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_rls_fail_closed_without_context_and_cross_tenant_isolation(
    api_client: TestClient,
    pg_test_db: dict[str, str],
) -> None:
    admin_email = f"admin_{uuid4().hex[:6]}@apolodigital.bo"
    admin_pwd = "AdminSuperSeguro!2026"
    _seed_platform_admin(admin_email, admin_pwd)

    admin_login = _login(api_client, admin_email, admin_pwd)
    admin_headers = {"Authorization": f"Bearer {admin_login['access_token']}"}

    # Crear Empresa A (La Paz) y Empresa B (Apolo)
    resp_a = api_client.post(
        "/api/v1/tenants",
        headers=admin_headers,
        json={
            "slug": f"empresa-a-{uuid4().hex[:6]}",
            "legal_name": "Comercializadora Aurífera La Paz SRL",
            "commercial_name": "Oro La Paz",
            "city_focus": "La Paz",
            "owner_email": f"owner_a_{uuid4().hex[:6]}@orolapaz.bo",
            "owner_full_name": "Dueño A",
            "owner_password": "OwnerASeguro!2026",
        },
    )
    assert resp_a.status_code == 201, resp_a.text
    tenant_a = resp_a.json()

    resp_b = api_client.post(
        "/api/v1/tenants",
        headers=admin_headers,
        json={
            "slug": f"empresa-b-{uuid4().hex[:6]}",
            "legal_name": "Cooperativa Minera Apolo SA",
            "commercial_name": "Oro Apolo",
            "city_focus": "Apolo",
            "owner_email": f"owner_b_{uuid4().hex[:6]}@oroapolo.bo",
            "owner_full_name": "Dueño B",
            "owner_password": "OwnerBSeguro!2026",
        },
    )
    assert resp_b.status_code == 201, resp_b.text
    tenant_b = resp_b.json()

    # 1. Fail-closed: goldmonitor_app SIN app.current_tenant_id debe devolver 0 filas
    app_dsn = pg_test_db["app_url"].replace("postgresql+psycopg://", "postgresql://")
    with psycopg.connect(app_dsn) as raw_conn:
        with raw_conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM tenants;")
            assert cur.fetchone()[0] == 0
            cur.execute("SELECT count(*) FROM tenant_users;")
            assert cur.fetchone()[0] == 0
            cur.execute("SELECT count(*) FROM tenant_audit_logs;")
            assert cur.fetchone()[0] == 0

    assert tenant_a["id"] != tenant_b["id"]


def test_cross_tenant_api_rls_pool_reuse_and_composite_fk(
    api_client: TestClient,
    pg_test_db: dict[str, str],
) -> None:
    admin_email = f"padmin_{uuid4().hex[:6]}@apolodigital.bo"
    _seed_platform_admin(admin_email, "AdminSuperSeguro!2026")
    admin_token = _login(api_client, admin_email, "AdminSuperSeguro!2026")["access_token"]
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    owner_a_email = f"ownera_{uuid4().hex[:6]}@lapaz.bo"
    owner_b_email = f"ownerb_{uuid4().hex[:6]}@apolo.bo"

    ta = api_client.post(
        "/api/v1/tenants",
        headers=admin_headers,
        json={
            "slug": f"lapaz-{uuid4().hex[:6]}",
            "legal_name": "Oro La Paz SRL",
            "commercial_name": "Oro La Paz",
            "city_focus": "La Paz",
            "owner_email": owner_a_email,
            "owner_full_name": "Carlos La Paz",
            "owner_password": "PasswordA!2026",
        },
    ).json()

    tb = api_client.post(
        "/api/v1/tenants",
        headers=admin_headers,
        json={
            "slug": f"apolo-{uuid4().hex[:6]}",
            "legal_name": "Oro Apolo SA",
            "commercial_name": "Oro Apolo",
            "city_focus": "Apolo",
            "owner_email": owner_b_email,
            "owner_full_name": "María Apolo",
            "owner_password": "PasswordB!2026",
        },
    ).json()

    tok_a = _login(api_client, owner_a_email, "PasswordA!2026")
    headers_a = {"Authorization": f"Bearer {tok_a['access_token']}"}

    # Intentar cambiar al Tenant B desde sesión del Tenant A -> 403
    switch_forbidden = api_client.post(
        "/api/v1/auth/switch-tenant",
        headers=headers_a,
        json={"tenant_id": tb["id"]},
    )
    assert switch_forbidden.status_code == 403

    # Tenant A ve únicamente sus datos y su propio audit log
    cur_a = api_client.get("/api/v1/tenants/current", headers=headers_a)
    assert cur_a.status_code == 200
    assert cur_a.json()["tenant"]["id"] == ta["id"]

    # Agregar un usuario compartido (multi-empresa) en Tenant A como VIEWER y en Tenant B como ADMIN
    shared_email = f"shared_{uuid4().hex[:6]}@consultor.bo"
    add_a = api_client.post(
        "/api/v1/tenant-users",
        headers=headers_a,
        json={
            "email": shared_email,
            "full_name": "Consultor Multi",
            "password": "SharedPassword!2026",
            "role": "VIEWER",
        },
    )
    assert add_a.status_code == 201

    tok_b = _login(api_client, owner_b_email, "PasswordB!2026")
    headers_b = {"Authorization": f"Bearer {tok_b['access_token']}"}
    add_b = api_client.post(
        "/api/v1/tenant-users",
        headers=headers_b,
        json={
            "email": shared_email,
            "full_name": "Consultor Multi",
            "role": "ADMIN",
        },
    )
    assert add_b.status_code == 201

    # Login del usuario compartido: múltiples membresías -> requiere switch-tenant explícito
    shared_login = _login(api_client, shared_email, "SharedPassword!2026")
    assert shared_login["active_tenant_id"] is None
    assert len(shared_login["memberships"]) == 2

    # Sin empresa seleccionada no puede acceder a rutas de tenant
    no_tenant_resp = api_client.get(
        "/api/v1/tenants/current",
        headers={"Authorization": f"Bearer {shared_login['access_token']}"},
    )
    assert no_tenant_resp.status_code == 403

    # Seleccionar Tenant A (VIEWER): puede leer /tenants/current, pero NO /audit-logs (403)
    sw_a = api_client.post(
        "/api/v1/auth/switch-tenant",
        headers={"Authorization": f"Bearer {shared_login['access_token']}"},
        json={"tenant_id": ta["id"]},
    )
    assert sw_a.status_code == 200
    tok_shared_a = sw_a.json()["access_token"]
    assert (
        api_client.get(
            "/api/v1/audit-logs",
            headers={"Authorization": f"Bearer {tok_shared_a}"},
        ).status_code
        == 403
    )

    # Seleccionar Tenant B (ADMIN): puede leer /audit-logs, pero SOLO ve logs de Tenant B
    sw_b = api_client.post(
        "/api/v1/auth/switch-tenant",
        headers={"Authorization": f"Bearer {shared_login['access_token']}"},
        json={"tenant_id": tb["id"]},
    )
    assert sw_b.status_code == 200
    tok_shared_b = sw_b.json()["access_token"]
    logs_b = api_client.get(
        "/api/v1/audit-logs",
        headers={"Authorization": f"Bearer {tok_shared_b}"},
    )
    assert logs_b.status_code == 200
    assert all(
        entry["after_state"].get("slug") != ta["slug"]
        for entry in logs_b.json()
        if entry.get("after_state")
    )

    # Prueba de reutilización de conexión en pool (pool_size=1) + bloqueo RLS al forjar tenant_id
    pooled_engine = build_engine(pg_test_db["app_url"], pool_size=1, max_overflow=0)
    try:
        from sqlalchemy.orm import sessionmaker

        SessionOne = sessionmaker(bind=pooled_engine, autoflush=False, autocommit=False)
        s1 = SessionOne()
        try:
            with s1.begin():
                set_tenant_rls_context(s1, ta["id"])
                assert s1.execute(text("SELECT count(*) FROM tenants")).scalar_one() == 1
                # Intentar insertar audit_log forjando tenant_id de B bajo contexto A -> falla RLS
                with pytest.raises(ProgrammingError):
                    s1.execute(
                        text(
                            "INSERT INTO tenant_audit_logs (id, tenant_id, action, entity_type) "
                            "VALUES (:id, :tid, 'FORGED', 'tenants')"
                        ),
                        {"id": uuid4(), "tid": tb["id"]},
                    )
        finally:
            s1.close()

        # Reutilizar exactamente la misma conexión física sin set_config -> debe devolver 0 filas
        s2 = SessionOne()
        try:
            with s2.begin():
                assert s2.execute(text("SELECT count(*) FROM tenants")).scalar_one() == 0
                assert s2.execute(text("SELECT count(*) FROM tenant_audit_logs")).scalar_one() == 0
        finally:
            s2.close()
    finally:
        pooled_engine.dispose()

    # 3. Prueba de FK compuesta entre tenants (migration_url con RLS simulado o owner role):
    # Incluso con privilegios del owner, no es posible enlazar un evento de A con una regla de B.
    owner_engine = build_engine(pg_test_db["migration_url"])
    try:
        with owner_engine.begin() as conn:
            rule_b_id = uuid4()
            owner_b_uid = conn.execute(
                text("SELECT id FROM users WHERE email = :email"),
                {"email": owner_b_email},
            ).scalar_one()
            conn.execute(
                text("SELECT set_config('app.current_tenant_id', :tid, true)"),
                {"tid": tb["id"]},
            )
            conn.execute(
                text(
                    "INSERT INTO tenant_alert_rules "
                    "(id, tenant_id, name, rule_type, metric_unit, threshold_value, "
                    "hysteresis_value, cooldown_minutes, trigger_state, is_enabled, "
                    "created_by_user_id) "
                    "VALUES (:id, :tid, 'Regla B', 'TARGET_PRICE', 'USD_OZ', "
                    "3800, 5, 60, 'ARMED', true, :uid)"
                ),
                {"id": rule_b_id, "tid": tb["id"], "uid": owner_b_uid},
            )
            conn.execute(
                text("SELECT set_config('app.current_tenant_id', :tid, true)"),
                {"tid": ta["id"]},
            )
            with pytest.raises(IntegrityError):
                conn.execute(
                    text(
                        "INSERT INTO tenant_alert_events "
                        "(id, tenant_id, rule_id, triggered_value, message, is_read) "
                        "VALUES (:id, :tid_a, :rule_b, 3810, 'Cross-tenant FK', false)"
                    ),
                    {"id": uuid4(), "tid_a": ta["id"], "rule_b": rule_b_id},
                )
    finally:
        owner_engine.dispose()
