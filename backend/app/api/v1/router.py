"""Agregador de routers de la API v1."""

from fastapi import APIRouter

from app.api.v1.alerts import router as alerts_router
from app.api.v1.auth import router as auth_router
from app.api.v1.commercial import router as commercial_router
from app.api.v1.exchange_rates import router as exchange_rates_router
from app.api.v1.plans import router as plans_router
from app.api.v1.platform import router as platform_router
from app.api.v1.pricing import router as pricing_router
from app.api.v1.quotes import router as quotes_router
from app.api.v1.tenants import router as tenants_router

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(auth_router)
api_v1_router.include_router(tenants_router)
api_v1_router.include_router(quotes_router)
api_v1_router.include_router(exchange_rates_router)
api_v1_router.include_router(pricing_router)
api_v1_router.include_router(alerts_router)
api_v1_router.include_router(commercial_router)
api_v1_router.include_router(plans_router)
api_v1_router.include_router(platform_router)
