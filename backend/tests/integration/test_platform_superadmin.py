"""Pruebas de integración para el módulo SuperAdmin /platform/* y políticas RLS."""

from uuid import uuid4

from fastapi.testclient import TestClient

from app.db.session import open_global_session
from app.models.global_models import User
from app.security.passwords import hash_password


def _login(api_client: TestClient, email: str, password: str) -> str:
    resp = api_client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return str(resp.json()["access_token"])


def test_platform_endpoints_require_superadmin_and_preserve_rls(
    api_client: TestClient,
) -> None:
    admin_email = f"super_{uuid4().hex[:6]}@apolodigital.bo"
    normal_email = f"user_{uuid4().hex[:6]}@apolodigital.bo"
    with open_global_session() as session:
        session.add(
            User(
                email=admin_email,
                password_hash=hash_password("SuperPass!2026"),
                full_name="Super Admin",
                is_active=True,
                is_platform_admin=True,
            )
        )
        session.add(
            User(
                email=normal_email,
                password_hash=hash_password("UserPass!2026"),
                full_name="Normal User",
                is_active=True,
                is_platform_admin=False,
            )
        )

    admin_headers = {"Authorization": f"Bearer {_login(api_client, admin_email, 'SuperPass!2026')}"}
    normal_headers = {
        "Authorization": f"Bearer {_login(api_client, normal_email, 'UserPass!2026')}"
    }

    # Usuario normal recibe 403 en /platform/*
    assert api_client.get("/api/v1/platform/metrics", headers=normal_headers).status_code == 403
    assert api_client.get("/api/v1/platform/tenants", headers=normal_headers).status_code == 403

    # Alta atómica de empresa A + OWNER con contraseña temporal
    slug_a = f"plat-a-{uuid4().hex[:6]}"
    owner_a_email = f"owner_a_{uuid4().hex[:6]}@apolo.bo"
    created_a = api_client.post(
        "/api/v1/platform/tenants",
        headers=admin_headers,
        json={
            "slug": slug_a,
            "legal_name": "Empresa A S.R.L.",
            "commercial_name": "Empresa A",
            "city_focus": "La Paz",
            "plan_code": "PRO",
            "owner_full_name": "Owner A",
            "owner_email": owner_a_email,
        },
    )
    assert created_a.status_code == 201
    body_a = created_a.json()
    tenant_a_id = body_a["tenant"]["id"]
    temp_pass = body_a["temporary_password"]
    assert temp_pass and body_a["must_change_password"] is True

    # OWNER A inicia sesión con su contraseña temporal y puede operar
    owner_a_tok = _login(api_client, owner_a_email, temp_pass)
    owner_a_headers = {"Authorization": f"Bearer {owner_a_tok}"}
    sub_ok = api_client.get("/api/v1/subscriptions/current", headers=owner_a_headers)
    assert sub_ok.status_code == 200

    # Suspensión con motivo obligatorio bloquea al tenant con 403
    susp = api_client.post(
        f"/api/v1/platform/tenants/{tenant_a_id}/suspend",
        headers=admin_headers,
        json={"reason": "Mora administrativa de prueba"},
    )
    assert susp.status_code == 200
    assert susp.json()["status"] == "SUSPENDED"

    blocked = api_client.get("/api/v1/subscriptions/current", headers=owner_a_headers)
    assert blocked.status_code == 403

    # Reactivación restaura el acceso
    react = api_client.post(
        f"/api/v1/platform/tenants/{tenant_a_id}/reactivate",
        headers=admin_headers,
        json={"reason": "Pago confirmado"},
    )
    assert react.status_code == 200
    assert react.json()["status"] == "ACTIVE"
    sub_ok = api_client.get("/api/v1/subscriptions/current", headers=owner_a_headers)
    assert sub_ok.status_code == 200

    # Soft delete marca status=DELETED y deleted_at
    deleted = api_client.delete(
        f"/api/v1/platform/tenants/{tenant_a_id}",
        headers=admin_headers,
    )
    assert deleted.status_code == 200
    assert deleted.json()["status"] == "DELETED"
    assert deleted.json()["deleted_at"] is not None

    # Auditoría y métricas globales accesibles
    metrics = api_client.get("/api/v1/platform/metrics", headers=admin_headers)
    assert metrics.status_code == 200
    logs = api_client.get("/api/v1/platform/audit-logs", headers=admin_headers)
    assert logs.status_code == 200
    actions = {item["action"] for item in logs.json()}
    assert {
        "TENANT_CREATED",
        "TENANT_SUSPENDED",
        "TENANT_REACTIVATED",
        "TENANT_SOFT_DELETED",
    } <= actions


def test_superadmin_reset_user_password_across_tenants_and_revokes_sessions(
    api_client: TestClient,
) -> None:
    admin_email = f"super_pwd_{uuid4().hex[:6]}@apolodigital.bo"
    with open_global_session() as session:
        session.add(
            User(
                email=admin_email,
                password_hash=hash_password("SuperPass!2026"),
                full_name="Super Admin Reset",
                is_active=True,
                is_platform_admin=True,
            )
        )

    admin_headers = {"Authorization": f"Bearer {_login(api_client, admin_email, 'SuperPass!2026')}"}

    # Crear empresa y usuario OWNER en su propio tenant
    owner_email = f"owner_rst_{uuid4().hex[:6]}@apolo.bo"
    created = api_client.post(
        "/api/v1/platform/tenants",
        headers=admin_headers,
        json={
            "slug": f"rst-{uuid4().hex[:6]}",
            "legal_name": "Reset Gold S.R.L.",
            "commercial_name": "Reset Gold",
            "city_focus": "Apolo",
            "plan_code": "PRO",
            "owner_full_name": "Owner Reset",
            "owner_email": owner_email,
        },
    )
    assert created.status_code == 201
    owner_id = created.json()["owner_user_id"]
    initial_pass = created.json()["temporary_password"]

    # Usuario inicia sesión y obtiene access + refresh token
    login_resp = api_client.post(
        "/api/v1/auth/login",
        json={"email": owner_email, "password": initial_pass},
    )
    assert login_resp.status_code == 200
    old_access = login_resp.json()["access_token"]
    old_refresh = login_resp.json()["refresh_token"]
    old_headers = {"Authorization": f"Bearer {old_access}"}

    # Usuario normal NO puede ejecutar reset-password (403)
    forbidden = api_client.post(
        f"/api/v1/admin/users/{owner_id}/reset-password",
        headers=old_headers,
        json={},
    )
    assert forbidden.status_code == 403

    # Contraseña débil rechazada con 422
    weak = api_client.post(
        f"/api/v1/admin/users/{owner_id}/reset-password",
        headers=admin_headers,
        json={"new_password": "weak"},
    )
    assert weak.status_code == 422

    # SuperAdmin restablece con contraseña manual válida
    reset_resp = api_client.post(
        f"/api/v1/admin/users/{owner_id}/reset-password",
        headers=admin_headers,
        json={"new_password": "NewStrong!2026"},
    )
    assert reset_resp.status_code == 200
    assert reset_resp.json()["success"] is True
    assert reset_resp.json()["message"] == "Contraseña restablecida correctamente"

    # Tokens anteriores (JWT y Refresh) quedan invalidados inmediatamente (401)
    assert api_client.get("/api/v1/auth/me", headers=old_headers).status_code == 401
    assert (
        api_client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh}).status_code
        == 401
    )

    # Nuevo login con la nueva contraseña funciona (200)
    new_tok = _login(api_client, owner_email, "NewStrong!2026")
    assert api_client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {new_tok}"}
    ).status_code == 200

    # Verificar auditoría PASSWORD_RESET
    logs = api_client.get(
        "/api/v1/platform/audit-logs?action=PASSWORD_RESET", headers=admin_headers
    )
    assert logs.status_code == 200
    assert len(logs.json()) >= 1
    assert logs.json()[0]["details_json"]["usuario_afectado"] == owner_id
