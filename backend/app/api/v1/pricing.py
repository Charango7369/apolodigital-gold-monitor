"""Router API v1 de precios en BOB, quilatajes, tasas privadas y estadísticas."""

from decimal import Decimal
from ipaddress import ip_address
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Request, status

from app.core.constants import ADMIN_ROLES
from app.schemas.pricing import (
    CurrentPricingResponse,
    PricingHistoryResponse,
    TenantExchangeRateCreateRequest,
    TenantExchangeRateOut,
    TenantExchangeRatesOverviewResponse,
    TenantPricingSettingsUpdateRequest,
)
from app.security.dependencies import require_roles, require_tenant_context
from app.security.jwt import TokenPayload
from app.services.pricing_service import PricingService

router = APIRouter(prefix="/pricing", tags=["pricing"])
_require_tenant_admin = require_roles(*ADMIN_ROLES)


def _extract_client_ip(request: Request) -> str | None:
    if not request.client or not request.client.host:
        return None
    try:
        return str(ip_address(request.client.host))
    except ValueError:
        return None


@router.get("/current", response_model=CurrentPricingResponse)
def get_current_pricing(
    principal: Annotated[TokenPayload, Depends(require_tenant_context)],
    mode: Annotated[
        Literal["OFFICIAL_BCB", "MANUAL_TENANT", "CUSTOM_COMPANY", "REFERENTIAL"] | None,
        Query(),
    ] = None,
    measured_purity: Annotated[Decimal | None, Query(gt=0, le=1)] = None,
) -> CurrentPricingResponse:
    """Calcula precios vigentes en USD/g y BOB/g por quilataje y pureza medida opcional."""
    assert principal.tenant_id is not None
    return PricingService().get_current_pricing(
        tenant_id=principal.tenant_id,
        mode_override=mode,
        measured_purity=measured_purity,
    )


@router.get("/history", response_model=PricingHistoryResponse)
def get_pricing_history(
    principal: Annotated[TokenPayload, Depends(require_tenant_context)],
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    mode: Annotated[
        Literal["OFFICIAL_BCB", "MANUAL_TENANT", "CUSTOM_COMPANY", "REFERENTIAL"] | None,
        Query(),
    ] = None,
) -> PricingHistoryResponse:
    """Devuelve serie histórica convertida a BOB y estadísticas del período."""
    assert principal.tenant_id is not None
    return PricingService().get_history_and_stats(
        tenant_id=principal.tenant_id,
        limit=limit,
        mode_override=mode,
    )


@router.get("/exchange-rates", response_model=TenantExchangeRatesOverviewResponse)
def list_tenant_exchange_rates(
    principal: Annotated[TokenPayload, Depends(require_tenant_context)],
) -> TenantExchangeRatesOverviewResponse:
    """Lista las tasas privadas y preferencias comerciales de la empresa activa."""
    assert principal.tenant_id is not None
    return PricingService().get_exchange_rates_overview(tenant_id=principal.tenant_id)


@router.post(
    "/exchange-rates",
    response_model=TenantExchangeRateOut,
    status_code=status.HTTP_201_CREATED,
)
def create_tenant_exchange_rate(
    payload: TenantExchangeRateCreateRequest,
    request: Request,
    principal: Annotated[TokenPayload, Depends(_require_tenant_admin)],
) -> TenantExchangeRateOut:
    """Registra una tasa manual/referencial/personalizada para la empresa activa."""
    assert principal.tenant_id is not None
    return PricingService().create_tenant_exchange_rate(
        tenant_id=principal.tenant_id,
        actor_user_id=principal.user_id,
        payload=payload,
        ip_address=_extract_client_ip(request),
    )


@router.put("/settings", response_model=TenantExchangeRatesOverviewResponse)
def update_pricing_settings(
    payload: TenantPricingSettingsUpdateRequest,
    request: Request,
    principal: Annotated[TokenPayload, Depends(_require_tenant_admin)],
) -> TenantExchangeRatesOverviewResponse:
    """Actualiza el modo de tipo de cambio y márgenes comerciales de la empresa activa."""
    assert principal.tenant_id is not None
    return PricingService().update_pricing_settings(
        tenant_id=principal.tenant_id,
        actor_user_id=principal.user_id,
        payload=payload,
        ip_address=_extract_client_ip(request),
    )
