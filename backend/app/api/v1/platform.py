"""Router FastAPI de SuperAdmin de plataforma (/platform/*)."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status

from app.schemas.platform import (
    PlatformAuditLogOut,
    PlatformMetricsOut,
    PlatformReasonRequest,
    PlatformTenantCreateRequest,
    PlatformTenantCreateResponse,
    PlatformTenantSummaryOut,
    PlatformTenantUpdateRequest,
    PlatformUserOut,
)
from app.security.dependencies import get_current_platform_admin
from app.security.jwt import TokenPayload
from app.services.platform_service import PlatformService

router = APIRouter(prefix="/platform", tags=["platform"])


@router.get("/metrics", response_model=PlatformMetricsOut)
def get_platform_metrics(
    _admin: Annotated[TokenPayload, Depends(get_current_platform_admin)],
) -> PlatformMetricsOut:
    """KPIs globales de empresas, usuarios, distribución de planes y auditoría reciente."""
    return PlatformService().get_metrics()


@router.get("/tenants", response_model=list[PlatformTenantSummaryOut])
def list_platform_tenants(
    _admin: Annotated[TokenPayload, Depends(get_current_platform_admin)],
    search: Annotated[str | None, Query()] = None,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    plan_code: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[PlatformTenantSummaryOut]:
    """Lista empresas con filtros y paginación."""
    return PlatformService().list_tenants(
        search=search,
        status_filter=status_filter,
        plan_code=plan_code,
        limit=limit,
        offset=offset,
    )


@router.get("/tenants/{tenant_id}", response_model=PlatformTenantSummaryOut)
def get_platform_tenant(
    tenant_id: UUID,
    _admin: Annotated[TokenPayload, Depends(get_current_platform_admin)],
) -> PlatformTenantSummaryOut:
    """Detalle de una empresa suscriptora."""
    return PlatformService().get_tenant(tenant_id)


@router.post(
    "/tenants",
    response_model=PlatformTenantCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_platform_tenant(
    payload: PlatformTenantCreateRequest,
    request: Request,
    admin: Annotated[TokenPayload, Depends(get_current_platform_admin)],
) -> PlatformTenantCreateResponse:
    """Alta atómica de empresa + suscripción + OWNER inicial."""
    return PlatformService().create_tenant_atomic(
        admin,
        payload,
        ip_raw=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )


@router.patch("/tenants/{tenant_id}", response_model=PlatformTenantSummaryOut)
def update_platform_tenant(
    tenant_id: UUID,
    payload: PlatformTenantUpdateRequest,
    request: Request,
    admin: Annotated[TokenPayload, Depends(get_current_platform_admin)],
) -> PlatformTenantSummaryOut:
    """Actualiza datos básicos y/o cambia el plan de la empresa."""
    return PlatformService().update_tenant(
        admin,
        tenant_id,
        payload,
        ip_raw=request.client.host if request.client else None,
    )


@router.post("/tenants/{tenant_id}/suspend", response_model=PlatformTenantSummaryOut)
def suspend_platform_tenant(
    tenant_id: UUID,
    payload: PlatformReasonRequest,
    request: Request,
    admin: Annotated[TokenPayload, Depends(get_current_platform_admin)],
) -> PlatformTenantSummaryOut:
    """Suspende una empresa registrando motivo obligatorio en auditoría."""
    return PlatformService().suspend_tenant(
        admin,
        tenant_id,
        payload.reason,
        ip_raw=request.client.host if request.client else None,
    )


@router.post("/tenants/{tenant_id}/reactivate", response_model=PlatformTenantSummaryOut)
def reactivate_platform_tenant(
    tenant_id: UUID,
    payload: PlatformReasonRequest,
    request: Request,
    admin: Annotated[TokenPayload, Depends(get_current_platform_admin)],
) -> PlatformTenantSummaryOut:
    """Reactiva una empresa suspendida registrando motivo en auditoría."""
    return PlatformService().reactivate_tenant(
        admin,
        tenant_id,
        payload.reason,
        ip_raw=request.client.host if request.client else None,
    )


@router.delete("/tenants/{tenant_id}", response_model=PlatformTenantSummaryOut)
def soft_delete_platform_tenant(
    tenant_id: UUID,
    request: Request,
    admin: Annotated[TokenPayload, Depends(get_current_platform_admin)],
) -> PlatformTenantSummaryOut:
    """Eliminación lógica (soft delete) de una empresa."""
    return PlatformService().soft_delete_tenant(
        admin,
        tenant_id,
        ip_raw=request.client.host if request.client else None,
    )


@router.get("/users", response_model=list[PlatformUserOut])
def list_platform_users(
    _admin: Annotated[TokenPayload, Depends(get_current_platform_admin)],
    tenant_id: Annotated[UUID | None, Query()] = None,
    role: Annotated[str | None, Query()] = None,
    is_active: Annotated[bool | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[PlatformUserOut]:
    """Vista global de usuarios filtrable por tenant, rol o estado."""
    return PlatformService().list_users(
        tenant_id=tenant_id,
        role=role,
        is_active=is_active,
        limit=limit,
        offset=offset,
    )


@router.get("/audit-logs", response_model=list[PlatformAuditLogOut])
def list_platform_audit_logs(
    _admin: Annotated[TokenPayload, Depends(get_current_platform_admin)],
    action: Annotated[str | None, Query()] = None,
    target_tenant_id: Annotated[UUID | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[PlatformAuditLogOut]:
    """Consulta paginada de eventos inmutables de auditoría de plataforma."""
    return PlatformService().list_audit_logs(
        action=action,
        target_tenant_id=target_tenant_id,
        limit=limit,
        offset=offset,
    )
