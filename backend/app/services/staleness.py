"""Evaluación de frescura de cotizaciones XAU/USD con ventana de cierre de fin de semana."""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal


@dataclass(frozen=True, slots=True)
class FreshnessEvaluation:
    """Resultado determinista de frescura y estado de mercado."""

    age_seconds: int
    is_stale: bool
    market_status: Literal["OPEN", "WEEKEND_CLOSED"]
    freshness_status: Literal["FRESH", "MARKET_CLOSED", "STALE"]


def is_xau_weekend_market_closed(dt_utc: datetime) -> bool:
    """Indica si el mercado spot XAU está en cierre de fin de semana (Vie 22:00-Dom 22:00 UTC)."""
    utc_dt = dt_utc.astimezone(UTC)
    weekday = utc_dt.weekday()  # Lunes=0 .. Viernes=4, Sábado=5, Domingo=6
    if weekday == 4 and utc_dt.hour >= 22:
        return True
    if weekday == 5:
        return True
    if weekday == 6 and utc_dt.hour < 22:
        return True
    return False


def evaluate_quote_freshness(
    *,
    captured_at_utc: datetime,
    now_utc: datetime,
    stale_threshold_seconds: int = 1800,
) -> FreshnessEvaluation:
    """Evalúa si una cotización está fresca, en cierre de fin de semana u obsoleta."""
    now = now_utc.astimezone(UTC)
    captured = captured_at_utc.astimezone(UTC)
    age_seconds = max(0, int((now - captured).total_seconds()))

    if is_xau_weekend_market_closed(now):
        # Si la última captura fue reciente o corresponde al cierre del viernes (<= 52h)
        max_weekend_age = 52 * 3600
        if age_seconds <= max_weekend_age:
            return FreshnessEvaluation(
                age_seconds=age_seconds,
                is_stale=False,
                market_status="WEEKEND_CLOSED",
                freshness_status="MARKET_CLOSED",
            )

    is_stale = age_seconds > stale_threshold_seconds
    return FreshnessEvaluation(
        age_seconds=age_seconds,
        is_stale=is_stale,
        market_status="OPEN",
        freshness_status="STALE" if is_stale else "FRESH",
    )
