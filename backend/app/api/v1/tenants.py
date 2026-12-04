"""Router API v1 de administración multiempresa, miembros y auditoría."""

from ipaddress import ip_address
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status

from app.core.constants import ADMIN_ROLES
from app.schemas.tenants import (
    AuditLogOut,
    TenantCreateRequest,
    TenantCurrentDetailResponse,
    TenantOut,
    TenantUserCreateRequest,
    TenantUserOut,
)
from app.security.dependencies import (
    require_platform_admin,
    require_roles,
    require_tenant_context,
)
from app.security.jwt import TokenPayload
from app.services.tenant_service import TenantService

router = APIRouter(tags=["tenants"])
_require_tenant_admin = require_roles(*ADMIN_ROLES)


def _extract_client_ip(request: Request) -> str | None:
    """Devuelve la IP del cliente solo si es una dirección IPv4/IPv6 válida."""
    if not request.client or not request.client.host:
        return None
    try:
        return str(ip_address(request.client.host))
    except ValueError:
        return None


@router.post("/tenants", response_model=TenantOut, status_code=status.HTTP_201_CREATED)
def create_tenant(
    payload: TenantCreateRequest,
    request: Request,
    principal: Annotated[TokenPayload, Depends(require_platform_admin)],
) -> TenantOut:
    """Crea una nueva empresa suscriptora (solo administrador de plataforma)."""
    return TenantService().create_tenant(
        principal, payload, ip_address=_extract_client_ip(request)
    )


@router.get("/tenants/current", response_model=TenantCurrentDetailResponse)
def get_current_tenant(
    principal: Annotated[TokenPayload, Depends(require_tenant_context)],
) -> TenantCurrentDetailResponse:
    """Obtiene información y configuración comercial de la empresa activa."""
    assert principal.tenant_id is not None
    return TenantService().get_current_tenant_detail(principal.tenant_id)


@router.get("/tenant-users", response_model=list[TenantUserOut])
def list_tenant_users(
    principal: Annotated[TokenPayload, Depends(_require_tenant_admin)],
) -> list[TenantUserOut]:
    """Lista los miembros de la empresa activa (OWNER/ADMIN)."""
    assert principal.tenant_id is not None
    return TenantService().list_tenant_users(principal.tenant_id)


@router.post("/tenant-users", response_model=TenantUserOut, status_code=status.HTTP_201_CREATED)
def add_tenant_user(
    payload: TenantUserCreateRequest,
    request: Request,
    principal: Annotated[TokenPayload, Depends(_require_tenant_admin)],
) -> TenantUserOut:
    """Agrega un usuario a la empresa activa y registra auditoría (OWNER/ADMIN)."""
    return TenantService().add_tenant_user(
        principal, payload, ip_address=_extract_client_ip(request)
    )


@router.get("/audit-logs", response_model=list[AuditLogOut])
def list_audit_logs(
    principal: Annotated[TokenPayload, Depends(_require_tenant_admin)],
    limit: int = Query(default=50, ge=1, le=200),
) -> list[AuditLogOut]:
    """Consulta la bitácora inmutable de la empresa activa (OWNER/ADMIN)."""
    assert principal.tenant_id is not None
    return TenantService().list_audit_logs(principal.tenant_id, limit=limit)
