"""Cálculos comerciales puros en Decimal exacto y sanitización CSV."""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from app.core.constants import THEORETICAL_PURITY_FACTORS
from app.services.pricing_math import compute_gram_bob, compute_gram_usd, round_display

_CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


@dataclass(frozen=True, slots=True)
class CommercialCalcResult:
    """Resultado determinista de calculadora y simulador comercial."""

    purity_factor_used: Decimal
    purity_source: Literal["THEORETICAL", "MEASURED"]
    karat_code: str | None
    pure_equivalent_grams: Decimal
    theoretical_gram_bob_exact: Decimal
    theoretical_gram_bob_display: Decimal
    base_total_bob_display: Decimal
    margin_pct: Decimal
    total_bob: Decimal


def resolve_purity(
    *,
    karat_code: str | None,
    measured_purity: Decimal | None,
) -> tuple[Decimal, Literal["THEORETICAL", "MEASURED"], str | None]:
    """Resuelve factor de pureza dando prioridad a la pureza medida."""
    if measured_purity is not None:
        if measured_purity <= 0 or measured_purity > Decimal("1"):
            raise ValueError("measured_purity debe estar en el rango (0, 1]")
        return measured_purity, "MEASURED", karat_code

    code = karat_code or "24K"
    factor = THEORETICAL_PURITY_FACTORS.get(code)
    if factor is None:
        raise ValueError(f"Quilataje no soportado: {code}")
    return factor, "THEORETICAL", code


def calculate_commercial_quote(
    *,
    operation_side: Literal["BUY", "SELL"],
    weight_grams: Decimal,
    spot_oz_usd: Decimal,
    exchange_rate_bob_per_usd: Decimal,
    karat_code: str | None = "24K",
    measured_purity: Decimal | None = None,
    margin_pct: Decimal = Decimal("0"),
    display_decimals: int = 2,
) -> CommercialCalcResult:
    """Calcula equivalencia 24K, valor teórico y total con margen BUY/SELL en Decimal."""
    if weight_grams <= 0:
        raise ValueError("weight_grams debe ser positivo")

    purity_factor, purity_source, resolved_karat = resolve_purity(
        karat_code=karat_code,
        measured_purity=measured_purity,
    )

    gram_usd = compute_gram_usd(spot_oz_usd)
    gram_bob_24k = compute_gram_bob(gram_usd, exchange_rate_bob_per_usd)
    theoretical_gram_bob_exact = gram_bob_24k * purity_factor
    pure_equivalent_grams = (weight_grams * purity_factor).quantize(
        Decimal("0.000001"), rounding=ROUND_HALF_UP
    )

    base_total_exact = weight_grams * theoretical_gram_bob_exact
    multiplier = (
        Decimal("1") - (margin_pct / Decimal("100"))
        if operation_side == "BUY"
        else Decimal("1") + (margin_pct / Decimal("100"))
    )
    total_exact = base_total_exact * multiplier

    return CommercialCalcResult(
        purity_factor_used=purity_factor,
        purity_source=purity_source,
        karat_code=resolved_karat,
        pure_equivalent_grams=pure_equivalent_grams,
        theoretical_gram_bob_exact=theoretical_gram_bob_exact.quantize(
            Decimal("0.000001"), rounding=ROUND_HALF_UP
        ),
        theoretical_gram_bob_display=round_display(theoretical_gram_bob_exact, display_decimals),
        base_total_bob_display=round_display(base_total_exact, 2),
        margin_pct=margin_pct,
        total_bob=round_display(total_exact, 2),
    )


def sanitize_csv_cell(value: str | None) -> str:
    """Neutraliza inyección de fórmulas en celdas CSV exportadas a Excel."""
    if value is None:
        return ""
    text = str(value)
    if text.startswith(_CSV_FORMULA_PREFIXES):
        return f"'{text}"
    return text
