"""Esquemas Pydantic comunes de salud y paginación."""

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Respuesta de estado del servicio."""

    status: str
    service: str
    environment: str


class DbHealthResponse(BaseModel):
    """Respuesta de verificación de conectividad a PostgreSQL."""

    status: str
    database: str
