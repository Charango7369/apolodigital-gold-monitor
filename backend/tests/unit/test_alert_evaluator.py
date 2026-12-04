"""Pruebas unitarias de evaluación de alertas, anti-duplicados, histéresis y rearme."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.services.alert_evaluator import AlertEvaluationContext, evaluate_alert_rule


def _ctx(
    *,
    price_oz_usd: Decimal = Decimal("3750"),
    gram_bob_24k: Decimal = Decimal("1450"),
    change_abs_usd: Decimal | None = Decimal("15"),
    change_pct: Decimal | None = Decimal("0.4"),
    is_stale: bool = False,
    consecutive_failures: int = 0,
    now_utc: datetime | None = None,
) -> AlertEvaluationContext:
    return AlertEvaluationContext(
        price_oz_usd=price_oz_usd,
        gram_bob_24k=gram_bob_24k,
        change_abs_usd=change_abs_usd,
        change_pct=change_pct,
        is_stale=is_stale,
        consecutive_failures=consecutive_failures,
        now_utc=now_utc or datetime(2026, 12, 4, 16, 0, tzinfo=UTC),
    )


def test_upper_threshold_fires_once_and_rearms_only_after_hysteresis_and_cooldown() -> None:
    t0 = datetime(2026, 12, 4, 16, 0, tzinfo=UTC)

    # 1. ARMED y supera umbral 3800 -> dispara y pasa a TRIGGERED
    out1 = evaluate_alert_rule(
        rule_name="Techo 3800",
        rule_type="UPPER_THRESHOLD",
        metric_unit="USD_OZ",
        purity_factor=None,
        threshold_value=Decimal("3800"),
        hysteresis_value=Decimal("20"),
        cooldown_minutes=60,
        current_trigger_state="ARMED",
        last_triggered_at_utc=None,
        ctx=_ctx(price_oz_usd=Decimal("3810"), now_utc=t0),
    )
    assert out1.should_fire is True
    assert out1.next_trigger_state == "TRIGGERED"

    # 2. Sigue en 3815 estando TRIGGERED -> NO duplica evento
    out2 = evaluate_alert_rule(
        rule_name="Techo 3800",
        rule_type="UPPER_THRESHOLD",
        metric_unit="USD_OZ",
        purity_factor=None,
        threshold_value=Decimal("3800"),
        hysteresis_value=Decimal("20"),
        cooldown_minutes=60,
        current_trigger_state="TRIGGERED",
        last_triggered_at_utc=t0,
        ctx=_ctx(price_oz_usd=Decimal("3815"), now_utc=t0 + timedelta(minutes=15)),
    )
    assert out2.should_fire is False
    assert out2.next_trigger_state == "TRIGGERED"

    # 3. Baja a 3790 (dentro de banda histéresis 3800-20=3780) tras cooldown -> sigue TRIGGERED
    out3 = evaluate_alert_rule(
        rule_name="Techo 3800",
        rule_type="UPPER_THRESHOLD",
        metric_unit="USD_OZ",
        purity_factor=None,
        threshold_value=Decimal("3800"),
        hysteresis_value=Decimal("20"),
        cooldown_minutes=60,
        current_trigger_state="TRIGGERED",
        last_triggered_at_utc=t0,
        ctx=_ctx(price_oz_usd=Decimal("3790"), now_utc=t0 + timedelta(minutes=65)),
    )
    assert out3.should_fire is False
    assert out3.next_trigger_state == "TRIGGERED"

    # 4. Baja a 3775 (< 3780) tras cooldown -> se rearma a ARMED
    out4 = evaluate_alert_rule(
        rule_name="Techo 3800",
        rule_type="UPPER_THRESHOLD",
        metric_unit="USD_OZ",
        purity_factor=None,
        threshold_value=Decimal("3800"),
        hysteresis_value=Decimal("20"),
        cooldown_minutes=60,
        current_trigger_state="TRIGGERED",
        last_triggered_at_utc=t0,
        ctx=_ctx(price_oz_usd=Decimal("3775"), now_utc=t0 + timedelta(minutes=70)),
    )
    assert out4.should_fire is False
    assert out4.next_trigger_state == "ARMED"


def test_other_rule_types_lower_percent_abs_stale_and_fetch_failure() -> None:
    low = evaluate_alert_rule(
        rule_name="Piso",
        rule_type="LOWER_THRESHOLD",
        metric_unit="USD_OZ",
        purity_factor=None,
        threshold_value=Decimal("3700"),
        hysteresis_value=Decimal("10"),
        cooldown_minutes=0,
        current_trigger_state="ARMED",
        last_triggered_at_utc=None,
        ctx=_ctx(price_oz_usd=Decimal("3695")),
    )
    assert low.should_fire is True

    pct = evaluate_alert_rule(
        rule_name="Volatilidad",
        rule_type="PERCENT_CHANGE",
        metric_unit="PCT",
        purity_factor=None,
        threshold_value=Decimal("1.5"),
        hysteresis_value=Decimal("0.2"),
        cooldown_minutes=0,
        current_trigger_state="ARMED",
        last_triggered_at_utc=None,
        ctx=_ctx(change_pct=Decimal("-1.8")),
    )
    assert pct.should_fire is True

    stale = evaluate_alert_rule(
        rule_name="Obsolescencia",
        rule_type="STALE_DATA",
        metric_unit="COUNT",
        purity_factor=None,
        threshold_value=Decimal("1"),
        hysteresis_value=Decimal("0"),
        cooldown_minutes=0,
        current_trigger_state="ARMED",
        last_triggered_at_utc=None,
        ctx=_ctx(is_stale=True),
    )
    assert stale.should_fire is True

    fail = evaluate_alert_rule(
        rule_name="Caída proveedor",
        rule_type="FETCH_FAILURE",
        metric_unit="COUNT",
        purity_factor=None,
        threshold_value=Decimal("3"),
        hysteresis_value=Decimal("0"),
        cooldown_minutes=0,
        current_trigger_state="ARMED",
        last_triggered_at_utc=None,
        ctx=_ctx(consecutive_failures=3),
    )
    assert fail.should_fire is True
