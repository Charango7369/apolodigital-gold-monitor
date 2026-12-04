"""Router API v1 de tipos de cambio oficiales USD/BOB (BCB y respaldo manual)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.db.session import open_global_session
from app.repositories.exchange_rate_repository import ExchangeRateRepository
from app.schemas.quotes import ManualOfficialRateRequest, OfficialExchangeRateOut
from app.security.dependencies import require_platform_admin, require_tenant_context
from app.security.jwt import TokenPayload
from app.services.exchange_rate_service import ExchangeRateService

router = APIRouter(prefix="/exchange-rates/official", tags=["exchange-rates"])


@router.get("/latest", response_model=OfficialExchangeRateOut)
def get_latest_official_exchange_rate(
    _principal: Annotated[TokenPayload, Depends(require_tenant_context)],
) -> OfficialExchangeRateOut:
    """Devuelve el último tipo de cambio oficial USD/BOB (BCB_AUTO o MANUAL_OVERRIDE)."""
    rate = ExchangeRateService().get_latest_official_rate()
    return OfficialExchangeRateOut.model_validate(rate)


@router.get("/history", response_model=list[OfficialExchangeRateOut])
def list_official_exchange_rates(
    _principal: Annotated[TokenPayload, Depends(require_tenant_context)],
    limit: int = Query(default=30, ge=1, le=365),
) -> list[OfficialExchangeRateOut]:
    """Lista el histórico de tipos de cambio oficiales USD/BOB."""
    with open_global_session() as session:
        rows = ExchangeRateRepository().list_official_rates(session, limit=limit)
        return [OfficialExchangeRateOut.model_validate(row) for row in rows]


@router.post("/manual", response_model=OfficialExchangeRateOut)
def set_manual_official_exchange_rate(
    payload: ManualOfficialRateRequest,
    _principal: Annotated[TokenPayload, Depends(require_platform_admin)],
) -> OfficialExchangeRateOut:
    """Registra o actualiza carga manual administrada del tipo de cambio oficial."""
    rate = ExchangeRateService().set_manual_override(
        effective_date=payload.effective_date,
        official_rate=payload.official_rate,
        table_number=payload.table_number,
    )
    return OfficialExchangeRateOut.model_validate(rate)
