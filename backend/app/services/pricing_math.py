"""Funciones matemáticas puras en Decimal exacto para conversión y quilatajes."""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from app.core.constants import THEORETICAL_PURITY_FACTORS, TROY_OUNCE_IN_GRAMS


@dataclass(frozen=True, slots=True)
class KaratPriceItem:
    """Precio calculado para un quilataje o pureza medida."""

    code: str
    purity_factor: Decimal
    is_measured: bool
    price_bob_per_gram_exact: Decimal
    price_bob_per_gram_display: Decimal


def round_display(value: Decimal, decimals: int = 2) -> Decimal:
    """Redondea un Decimal únicamente para presentación usando ROUND_HALF_UP."""
    quantum = Decimal("1") if decimals == 0 else Decimal(f"1e-{decimals}")
    return value.quantize(quantum, rounding=ROUND_HALF_UP)


def compute_gram_usd(price_oz_usd: Decimal) -> Decimal:
    """Convierte precio por onza troy USD a precio por gramo USD sin redondear."""
    if price_oz_usd <= 0:
        raise ValueError("price_oz_usd debe ser positivo")
    return price_oz_usd / TROY_OUNCE_IN_GRAMS


def compute_gram_bob(gram_usd: Decimal, exchange_rate_bob_per_usd: Decimal) -> Decimal:
    """Convierte precio por gramo USD a BOB sin redondear."""
    if exchange_rate_bob_per_usd <= 0:
        raise ValueError("exchange_rate_bob_per_usd debe ser positivo")
    return gram_usd * exchange_rate_bob_per_usd


def compute_purity_gram_bob(gram_bob_24k: Decimal, purity_factor: Decimal) -> Decimal:
    """Calcula precio por gramo en BOB según pureza (0 < purity <= 1) sin redondear."""
    if purity_factor <= 0 or purity_factor > Decimal("1"):
        raise ValueError("purity_factor debe estar en el rango (0, 1]")
    return gram_bob_24k * purity_factor


def compute_karat_breakdown(
    *,
    price_oz_usd: Decimal,
    exchange_rate_bob_per_usd: Decimal,
    measured_purity: Decimal | None = None,
    display_decimals: int = 2,
) -> tuple[Decimal, Decimal, list[KaratPriceItem]]:
    """Calcula gramo USD, gramo BOB 24K y desglose por quilatajes (+ pureza medida opcional)."""
    gram_usd = compute_gram_usd(price_oz_usd)
    gram_bob_24k = compute_gram_bob(gram_usd, exchange_rate_bob_per_usd)

    items: list[KaratPriceItem] = []
    for code, factor in THEORETICAL_PURITY_FACTORS.items():
        exact_bob = compute_purity_gram_bob(gram_bob_24k, factor)
        items.append(
            KaratPriceItem(
                code=code,
                purity_factor=factor,
                is_measured=False,
                price_bob_per_gram_exact=exact_bob,
                price_bob_per_gram_display=round_display(exact_bob, display_decimals),
            )
        )

    if measured_purity is not None:
        exact_measured = compute_purity_gram_bob(gram_bob_24k, measured_purity)
        items.append(
            KaratPriceItem(
                code="MEASURED",
                purity_factor=measured_purity,
                is_measured=True,
                price_bob_per_gram_exact=exact_measured,
                price_bob_per_gram_display=round_display(exact_measured, display_decimals),
            )
        )

    return gram_usd, gram_bob_24k, items
