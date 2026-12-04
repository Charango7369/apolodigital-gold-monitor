"""Pruebas unitarias de matemática exacta en Decimal (conversión USD->BOB y quilatajes)."""

from decimal import Decimal

import pytest

from app.services.pricing_math import (
    compute_gram_bob,
    compute_gram_usd,
    compute_karat_breakdown,
    compute_purity_gram_bob,
    round_display,
)


def test_exact_troy_ounce_bob_and_karat_reference_vectors() -> None:
    spot_oz_usd = Decimal("3724.855")
    tc_bob = Decimal("12.03")

    gram_usd, gram_bob_24k, breakdown = compute_karat_breakdown(
        price_oz_usd=spot_oz_usd,
        exchange_rate_bob_per_usd=tc_bob,
        measured_purity=Decimal("0.8950"),
        display_decimals=2,
    )

    assert isinstance(gram_usd, Decimal)
    assert isinstance(gram_bob_24k, Decimal)
    assert round_display(gram_usd, 2) == Decimal("119.76")
    assert round_display(gram_bob_24k, 2) == Decimal("1440.68")

    by_code = {item.code: item for item in breakdown}
    assert by_code["24K"].price_bob_per_gram_display == Decimal("1440.68")
    assert by_code["22K"].price_bob_per_gram_display == Decimal("1320.67")
    assert by_code["18K"].price_bob_per_gram_display == Decimal("1080.51")
    assert by_code["14K"].price_bob_per_gram_display == Decimal("840.35")
    assert by_code["10K"].price_bob_per_gram_display == Decimal("600.33")
    assert by_code["MEASURED"].is_measured is True
    assert by_code["MEASURED"].price_bob_per_gram_display == Decimal("1289.40")


def test_invalid_inputs_raise_value_error() -> None:
    with pytest.raises(ValueError):
        compute_gram_usd(Decimal("0"))
    with pytest.raises(ValueError):
        compute_gram_bob(Decimal("100"), Decimal("-1"))
    with pytest.raises(ValueError):
        compute_purity_gram_bob(Decimal("1000"), Decimal("1.0001"))
    with pytest.raises(ValueError):
        compute_purity_gram_bob(Decimal("1000"), Decimal("0"))
