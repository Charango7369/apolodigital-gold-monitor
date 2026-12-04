"""Pruebas unitarias de calculadora, simulador comercial y sanitización CSV."""

from decimal import Decimal

from app.services.commercial_math import calculate_commercial_quote, sanitize_csv_cell


def test_commercial_buy_and_sell_with_measured_purity_override() -> None:
    spot = Decimal("3724.855")
    tc = Decimal("12.03")

    # 10g 18K (0.7500) BUY con 2% de descuento comercial
    buy_res = calculate_commercial_quote(
        operation_side="BUY",
        weight_grams=Decimal("10"),
        spot_oz_usd=spot,
        exchange_rate_bob_per_usd=tc,
        karat_code="18K",
        measured_purity=None,
        margin_pct=Decimal("2.0"),
    )
    assert buy_res.purity_source == "THEORETICAL"
    assert buy_res.purity_factor_used == Decimal("0.7500")
    assert buy_res.pure_equivalent_grams == Decimal("7.500000")
    assert buy_res.theoretical_gram_bob_display == Decimal("1080.51")
    assert buy_res.base_total_bob_display == Decimal("10805.06")
    # 10805.0635... * 0.98 = 10588.9622... -> 10588.96
    assert buy_res.total_bob == Decimal("10588.96")

    # Pureza medida 0.8950 reemplaza el factor teórico 18K; SELL con +1.5%
    sell_res = calculate_commercial_quote(
        operation_side="SELL",
        weight_grams=Decimal("10"),
        spot_oz_usd=spot,
        exchange_rate_bob_per_usd=tc,
        karat_code="18K",
        measured_purity=Decimal("0.8950"),
        margin_pct=Decimal("1.5"),
    )
    assert sell_res.purity_source == "MEASURED"
    assert sell_res.purity_factor_used == Decimal("0.8950")
    assert sell_res.pure_equivalent_grams == Decimal("8.950000")
    # 12894.04246... * 1.015 = 13087.45309... -> 13087.45
    assert sell_res.total_bob == Decimal("13087.45")


def test_sanitize_csv_cell_neutralizes_formulas() -> None:
    assert sanitize_csv_cell("=CMD|' /C calc'!A0") == "'=CMD|' /C calc'!A0"
    assert sanitize_csv_cell("+1+1") == "'+1+1"
    assert sanitize_csv_cell("-10") == "'-10"
    assert sanitize_csv_cell("@SUM(A1:A2)") == "'@SUM(A1:A2)"
    assert sanitize_csv_cell("Lote Apolo 01") == "Lote Apolo 01"
    assert sanitize_csv_cell(None) == ""
