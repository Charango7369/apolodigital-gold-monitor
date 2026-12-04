"""Evaluador puro de reglas de alerta con histéresis y máquina de estados de rearme."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Literal


@dataclass(frozen=True, slots=True)
class AlertEvaluationContext:
    """Contexto de mercado y salud de ingesta para evaluar una regla."""

    price_oz_usd: Decimal
    gram_bob_24k: Decimal
    change_abs_usd: Decimal | None
    change_pct: Decimal | None
    is_stale: bool
    consecutive_failures: int
    now_utc: datetime


@dataclass(frozen=True, slots=True)
class AlertEvaluationOutcome:
    """Resultado determinista de evaluación sobre una regla."""

    should_fire: bool
    next_trigger_state: Literal["ARMED", "TRIGGERED"]
    metric_value: Decimal
    message: str | None = None


def _compute_metric_value(
    *,
    rule_type: str,
    metric_unit: str,
    purity_factor: Decimal | None,
    ctx: AlertEvaluationContext,
) -> Decimal:
    if rule_type == "PERCENT_CHANGE":
        return abs(ctx.change_pct or Decimal("0"))
    if rule_type == "ABSOLUTE_CHANGE":
        return abs(ctx.change_abs_usd or Decimal("0"))
    if rule_type == "STALE_DATA":
        return Decimal("1") if ctx.is_stale else Decimal("0")
    if rule_type == "FETCH_FAILURE":
        return Decimal(ctx.consecutive_failures)

    if metric_unit == "BOB_GRAM":
        factor = purity_factor if purity_factor is not None else Decimal("1")
        return ctx.gram_bob_24k * factor
    return ctx.price_oz_usd


def _condition_met(rule_type: str, value: Decimal, threshold: Decimal) -> bool:
    if rule_type in ("TARGET_PRICE", "UPPER_THRESHOLD", "PERCENT_CHANGE", "ABSOLUTE_CHANGE"):
        return value >= threshold
    if rule_type == "LOWER_THRESHOLD":
        return value <= threshold
    if rule_type == "STALE_DATA":
        return value >= Decimal("1")
    if rule_type == "FETCH_FAILURE":
        return value >= threshold
    return False


def _rearm_condition_met(
    rule_type: str,
    value: Decimal,
    threshold: Decimal,
    hysteresis: Decimal,
) -> bool:
    if rule_type in ("TARGET_PRICE", "UPPER_THRESHOLD", "PERCENT_CHANGE", "ABSOLUTE_CHANGE"):
        return value < (threshold - hysteresis)
    if rule_type == "LOWER_THRESHOLD":
        return value > (threshold + hysteresis)
    if rule_type == "STALE_DATA":
        return value == Decimal("0")
    if rule_type == "FETCH_FAILURE":
        return value == Decimal("0")
    return False


def evaluate_alert_rule(
    *,
    rule_name: str,
    rule_type: str,
    metric_unit: str,
    purity_factor: Decimal | None,
    threshold_value: Decimal,
    hysteresis_value: Decimal,
    cooldown_minutes: int,
    current_trigger_state: str,
    last_triggered_at_utc: datetime | None,
    ctx: AlertEvaluationContext,
) -> AlertEvaluationOutcome:
    """Evalúa disparo único y rearme automático con histéresis + cooldown."""
    value = _compute_metric_value(
        rule_type=rule_type,
        metric_unit=metric_unit,
        purity_factor=purity_factor,
        ctx=ctx,
    )
    met = _condition_met(rule_type, value, threshold_value)

    if current_trigger_state == "ARMED":
        if met:
            msg = (
                f"Alerta '{rule_name}' ({rule_type}): valor={value:.2f} "
                f"superó/alcanzó umbral={threshold_value:.2f} ({metric_unit})"
            )
            return AlertEvaluationOutcome(
                should_fire=True,
                next_trigger_state="TRIGGERED",
                metric_value=value,
                message=msg,
            )
        return AlertEvaluationOutcome(
            should_fire=False,
            next_trigger_state="ARMED",
            metric_value=value,
        )

    # Estado TRIGGERED: verificar si cumple cooldown + histéresis para rearmarse
    cooldown_elapsed = True
    if last_triggered_at_utc is not None and cooldown_minutes > 0:
        elapsed = ctx.now_utc.astimezone(UTC) - last_triggered_at_utc.astimezone(UTC)
        cooldown_elapsed = elapsed >= timedelta(minutes=cooldown_minutes)

    if cooldown_elapsed and _rearm_condition_met(
        rule_type, value, threshold_value, hysteresis_value
    ):
        return AlertEvaluationOutcome(
            should_fire=False,
            next_trigger_state="ARMED",
            metric_value=value,
        )

    return AlertEvaluationOutcome(
        should_fire=False,
        next_trigger_state="TRIGGERED",
        metric_value=value,
    )
