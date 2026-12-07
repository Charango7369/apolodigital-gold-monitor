"""Router API v1 de calculadora de pureza, simulador comercial e informes."""

from ipaddress import ip_address
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import Response

from app.core.constants import WRITER_ROLES
from app.schemas.commercial import (
    CommercialCalculateRequest,
    CommercialCalculationOut,
    SimulationOut,
)
from app.security.dependencies import (
    TenantContext,
    require_plan_feature,
    require_roles,
    require_tenant_context,
)
from app.security.jwt import TokenPayload
from app.services.commercial_service import CommercialService

router = APIRouter(prefix="/commercial", tags=["commercial"])
_require_writer = require_roles(*WRITER_ROLES)


def _extract_client_ip(request: Request) -> str | None:
    if not request.client or not request.client.host:
        return None
    try:
        return str(ip_address(request.client.host))
    except ValueError:
        return None


@router.post("/calculate", response_model=CommercialCalculationOut)
def calculate_commercial(
    payload: CommercialCalculateRequest,
    principal: Annotated[TokenPayload, Depends(require_tenant_context)],
) -> CommercialCalculationOut:
    """Calcula conversión por peso, pureza/quilataje y margen sin persistir."""
    assert principal.tenant_id is not None
    return CommercialService().calculate(tenant_id=principal.tenant_id, payload=payload)


@router.post("/simulations", response_model=SimulationOut, status_code=status.HTTP_201_CREATED)
def create_simulation(
    payload: CommercialCalculateRequest,
    request: Request,
    principal: Annotated[TokenPayload, Depends(_require_writer)],
) -> SimulationOut:
    """Guarda una simulación comercial inmutable bajo RLS y registra auditoría."""
    assert principal.tenant_id is not None
    return CommercialService().create_simulation(
        tenant_id=principal.tenant_id,
        actor_user_id=principal.user_id,
        payload=payload,
        ip_address=_extract_client_ip(request),
    )


@router.get("/simulations", response_model=list[SimulationOut])
def list_simulations(
    principal: Annotated[TokenPayload, Depends(require_tenant_context)],
    operation_side: Annotated[Literal["BUY", "SELL"] | None, Query()] = None,
    city_context: Annotated[
        Literal["LA_PAZ", "APOLO", "MAPIRI", "GUANAY", "TEOPONTE", "OTHER"] | None, Query()
    ] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
) -> list[SimulationOut]:
    """Lista las simulaciones comerciales de la empresa activa."""
    assert principal.tenant_id is not None
    return CommercialService().list_simulations(
        tenant_id=principal.tenant_id,
        operation_side=operation_side,
        city_context=city_context,
        limit=limit,
    )


@router.get("/simulations/export.csv")
def export_simulations_csv(
    tenant: Annotated[TenantContext, Depends(require_plan_feature("excel_export"))],
    operation_side: Annotated[Literal["BUY", "SELL"] | None, Query()] = None,
    city_context: Annotated[
        Literal["LA_PAZ", "APOLO", "MAPIRI", "GUANAY", "TEOPONTE", "OTHER"] | None, Query()
    ] = None,
) -> Response:
    """Exporta las simulaciones comerciales de la empresa activa en formato CSV."""
    csv_body = CommercialService().export_simulations_csv(
        tenant_id=tenant.id,
        operation_side=operation_side,
        city_context=city_context,
    )
    return Response(
        content=csv_body,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="simulaciones_gold_monitor.csv"'},
    )
