"""Pruebas de integración para Fase 1 (Seguridad: refresh, login_attempts) y Fase 2 (Planes)."""

from uuid import uuid4

from fastapi.testclient import TestClient

from app.db.session import open_global_session
from app.models.global_models import User
from app.security.passwords import hash_password
from app.security.rate_limit import reset_rate_limits


def _create_platform_admin(api_client: TestClient) -> dict[str, str]:
    email = f"padmin_saas_{uuid4().hex[:6]}@apolodigital.bo"
    with open_global_session() as session:
        session.add(
            User(
                email=email,
                password_hash=hash_password("AdminPass!2026"),
                full_name="Platform Admin SaaS",
                is_active=True,
                is_platform_admin=True,
            )
        )
    resp = api_client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "AdminPass!2026"},
    )
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_refresh_token_rotation_and_login_lockout(api_client: TestClient) -> None:
    reset_rate_limits()
    user_email = f"sec_{uuid4().hex[:6]}@apolodigital.bo"
    with open_global_session() as session:
        session.add(
            User(
                email=user_email,
                password_hash=hash_password("ValidPass!2026"),
                full_name="Security User",
                is_active=True,
                is_platform_admin=False,
            )
        )

    # 1. Login exitoso devuelve refresh_token y rotación lo invalida tras primer uso
    login_resp = api_client.post(
        "/api/v1/auth/login",
        json={"email": user_email, "password": "ValidPass!2026"},
    )
    assert login_resp.status_code == 200
    refresh_1 = login_resp.json()["refresh_token"]
    assert refresh_1

    rot_resp = api_client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert rot_resp.status_code == 200
    refresh_2 = rot_resp.json()["refresh_token"]
    assert refresh_2 and refresh_2 != refresh_1

    # Reusar refresh_1 revocado falla con 401
    reused_resp = api_client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert reused_resp.status_code == 401

    # Logout revoca refresh_2
    logout_resp = api_client.post("/api/v1/auth/logout", json={"refresh_token": refresh_2})
    assert logout_resp.status_code == 204
    after_logout = api_client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_2})
    assert after_logout.status_code == 401

    # 2. 5 intentos fallidos disparan bloqueo temporal (429) en el 6to
    for _ in range(5):
        bad = api_client.post(
            "/api/v1/auth/login",
            json={"email": user_email, "password": "WrongPassword!99"},
        )
        assert bad.status_code == 401

    locked = api_client.post(
        "/api/v1/auth/login",
        json={"email": user_email, "password": "ValidPass!2026"},
    )
    assert locked.status_code == 429


def test_plan_limits_and_subscription_upgrade_flow(api_client: TestClient) -> None:
    reset_rate_limits()
    admin_headers = _create_platform_admin(api_client)
    slug = f"free-co-{uuid4().hex[:6]}"
    owner_email = f"owner_{uuid4().hex[:6]}@free.bo"

    # Crear tenant en Plan FREE (1 usuario, 2 alertas, sin export CSV)
    created = api_client.post(
        "/api/v1/tenants",
        headers=admin_headers,
        json={
            "slug": slug,
            "legal_name": "Free Gold S.R.L.",
            "commercial_name": "Free Gold",
            "city_focus": "La Paz",
            "owner_email": owner_email,
            "owner_full_name": "Free Owner",
            "owner_password": "OwnerPass!2026",
            "plan_code": "FREE",
        },
    )
    assert created.status_code == 201
    tenant_id = created.json()["id"]
    assert created.json()["plan_code"] == "FREE"

    owner_tok = api_client.post(
        "/api/v1/auth/login",
        json={"email": owner_email, "password": "OwnerPass!2026"},
    ).json()["access_token"]
    owner_headers = {"Authorization": f"Bearer {owner_tok}"}

    # Plan FREE: máximo 1 usuario (ya existe el OWNER), agregar 2do falla con 403
    add_user = api_client.post(
        "/api/v1/tenant-users",
        headers=owner_headers,
        json={
            "email": f"u2_{uuid4().hex[:6]}@free.bo",
            "full_name": "Usuario Extra",
            "password": "UserPass!2026",
            "role": "ANALYST",
        },
    )
    assert add_user.status_code == 403
    assert add_user.json()["code"] == "plan_limit_exceeded"

    # Plan FREE: máximo 2 alertas, la 3ra falla con 403
    for idx in range(2):
        r = api_client.post(
            "/api/v1/alerts/rules",
            headers=owner_headers,
            json={
                "name": f"Alerta {idx + 1}",
                "rule_type": "UPPER_THRESHOLD",
                "metric_unit": "USD_OZ",
                "threshold_value": "4000",
                "hysteresis_value": "10",
                "cooldown_minutes": 60,
            },
        )
        assert r.status_code == 201

    third_alert = api_client.post(
        "/api/v1/alerts/rules",
        headers=owner_headers,
        json={
            "name": "Alerta 3",
            "rule_type": "UPPER_THRESHOLD",
            "metric_unit": "USD_OZ",
            "threshold_value": "4100",
            "hysteresis_value": "10",
            "cooldown_minutes": 60,
        },
    )
    assert third_alert.status_code == 403
    assert third_alert.json()["code"] == "plan_limit_exceeded"

    # Plan FREE: export CSV bloqueado (403)
    csv_blocked = api_client.get("/api/v1/commercial/simulations/export.csv", headers=owner_headers)
    assert csv_blocked.status_code == 403

    # Upgrade a PRO por platform admin desbloquea export CSV y más alertas
    upgraded = api_client.patch(
        f"/api/v1/admin/tenants/{tenant_id}/subscription",
        headers=admin_headers,
        json={"plan_code": "PRO", "status": "ACTIVE"},
    )
    assert upgraded.status_code == 200
    assert upgraded.json()["plan_code"] == "PRO"

    csv_ok = api_client.get("/api/v1/commercial/simulations/export.csv", headers=owner_headers)
    assert csv_ok.status_code == 200

    # Suspender tenant bloquea acceso vía get_current_tenant()
    suspended = api_client.patch(
        f"/api/v1/admin/tenants/{tenant_id}/subscription",
        headers=admin_headers,
        json={"plan_code": "PRO", "status": "SUSPENDED"},
    )
    assert suspended.status_code == 200
    sub_blocked = api_client.get("/api/v1/subscriptions/current", headers=owner_headers)
    assert sub_blocked.status_code == 403
