"""Fábrica de proveedores configurables por entorno."""

from app.core.config import Settings, get_settings
from app.integrations.providers.base import GoldQuoteProvider
from app.integrations.providers.bcb import BcbExchangeRateAdapter
from app.integrations.providers.goldapi_com import GoldApiComAdapter
from app.integrations.providers.goldapi_net import GoldApiNetAdapter


def build_gold_quote_provider(settings: Settings | None = None) -> GoldQuoteProvider:
    """Instancia el adaptador de oro activo según configuración."""
    cfg = settings or get_settings()
    if cfg.gold_quote_provider == "goldapi_net":
        return GoldApiNetAdapter(
            api_key=cfg.goldapi_api_key,
            base_url=cfg.goldapi_base_url,
            timeout_seconds=cfg.goldapi_timeout_seconds,
        )
    return GoldApiComAdapter(
        base_url=cfg.goldapi_com_base_url,
        timeout_seconds=cfg.goldapi_timeout_seconds,
    )


def build_bcb_provider(settings: Settings | None = None) -> BcbExchangeRateAdapter:
    """Instancia el adaptador del Banco Central de Bolivia."""
    cfg = settings or get_settings()
    return BcbExchangeRateAdapter(
        base_url=cfg.bcb_base_url,
        timeout_seconds=cfg.bcb_timeout_seconds,
    )
