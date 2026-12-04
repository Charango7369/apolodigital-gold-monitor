"""Router API v1 de cotizaciones internacionales XAU/USD."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.db.session import open_global_session
from app.repositories.market_quote_repository import MarketQuoteRepository
from app.schemas.quotes import IngestionRunResponse, LatestQuoteResponse, MarketQuoteOut
from app.security.dependencies import require_platform_admin, require_tenant_context
from app.security.jwt import TokenPayload
from app.services.quote_ingestion_service import QuoteIngestionService
from app.services.staleness import evaluate_quote_freshness

router = APIRouter(prefix="/quotes", tags=["quotes"])


@router.get("/latest", response_model=LatestQuoteResponse)
def get_latest_quote(
    _principal: Annotated[TokenPayload, Depends(require_tenant_context)],
) -> LatestQuoteResponse:
    """Devuelve la última cotización XAU/USD válida con estado de frescura."""
    settings = get_settings()
    with open_global_session() as session:
        quote = MarketQuoteRepository().get_latest_quote(session, symbol="XAUUSD")
        if quote is None:
            raise NotFoundError("Aún no existen cotizaciones registradas")
        freshness = evaluate_quote_freshness(
            captured_at_utc=quote.captured_at_utc,
            now_utc=datetime.now(UTC),
            stale_threshold_seconds=settings.stale_threshold_seconds,
        )
        return LatestQuoteResponse(
            quote=MarketQuoteOut.model_validate(quote),
            age_seconds=freshness.age_seconds,
            is_stale=freshness.is_stale,
            market_status=freshness.market_status,
            freshness_status=freshness.freshness_status,
        )


@router.get("/history", response_model=list[MarketQuoteOut])
def list_quote_history(
    _principal: Annotated[TokenPayload, Depends(require_tenant_context)],
    limit: int = Query(default=100, ge=1, le=500),
) -> list[MarketQuoteOut]:
    """Lista la serie histórica global de cotizaciones XAU/USD."""
    with open_global_session() as session:
        rows = MarketQuoteRepository().list_quotes(session, symbol="XAUUSD", limit=limit)
        return [MarketQuoteOut.model_validate(row) for row in rows]


@router.post("/ingest-now", response_model=IngestionRunResponse)
def trigger_quote_ingestion(
    _principal: Annotated[TokenPayload, Depends(require_platform_admin)],
) -> IngestionRunResponse:
    """Dispara una captura global controlada (solo administrador de plataforma)."""
    result = QuoteIngestionService().ingest_once()
    return IngestionRunResponse(
        status=result.status,
        bucket_utc=result.bucket_utc,
        provider_code=result.provider_code,
        quote_id=result.quote_id,
        price_oz_usd=result.price_oz_usd,
        detail=result.detail,
    )
