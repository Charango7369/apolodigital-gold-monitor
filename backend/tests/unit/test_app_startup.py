"""Pruebas unitarias de arranque FastAPI y registro de rutas."""

from fastapi.testclient import TestClient

from app.main import create_app


def test_health_endpoint_and_routes_registered() -> None:
    app = create_app()
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"

    route_paths = {route.path for route in app.routes}
    assert "/health" in route_paths
    assert "/health/db" in route_paths
    assert "/api/v1/auth/login" in route_paths
    assert "/api/v1/auth/switch-tenant" in route_paths
    assert "/api/v1/tenants" in route_paths
    assert "/api/v1/tenants/current" in route_paths
    assert "/api/v1/tenant-users" in route_paths
    assert "/api/v1/audit-logs" in route_paths
    assert "/api/v1/quotes/latest" in route_paths
    assert "/api/v1/quotes/history" in route_paths
    assert "/api/v1/exchange-rates/official/latest" in route_paths
    assert "/api/v1/exchange-rates/official/manual" in route_paths
    assert "/api/v1/pricing/current" in route_paths
    assert "/api/v1/pricing/history" in route_paths
    assert "/api/v1/pricing/exchange-rates" in route_paths
    assert "/api/v1/pricing/settings" in route_paths
    assert "/api/v1/alerts/rules" in route_paths
    assert "/api/v1/alerts/events" in route_paths
    assert "/api/v1/commercial/calculate" in route_paths
    assert "/api/v1/commercial/simulations" in route_paths
    assert "/api/v1/commercial/simulations/export.csv" in route_paths
