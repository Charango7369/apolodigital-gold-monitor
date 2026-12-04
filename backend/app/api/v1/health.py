"""Endpoints de estado y conectividad del servicio."""

from fastapi import APIRouter
from sqlalchemy import text

from app.core.config import get_settings
from app.db.session import open_global_session
from app.schemas.common import DbHealthResponse, HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    """Verificación básica de vida del servidor HTTP."""
    settings = get_settings()
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        environment=settings.app_env,
    )


@router.get("/health/db", response_model=DbHealthResponse)
def database_health_check() -> DbHealthResponse:
    """Verificación de conectividad real contra PostgreSQL."""
    with open_global_session() as session:
        session.execute(text("SELECT 1"))
    return DbHealthResponse(status="ok", database="postgresql")
