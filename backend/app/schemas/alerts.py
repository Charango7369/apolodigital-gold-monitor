"""Esquemas Pydantic para reglas y eventos de alertas por empresa."""

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

AlertRuleType = Literal[
    "TARGET_PRICE",
    "PERCENT_CHANGE",
    "ABSOLUTE_CHANGE",
    "UPPER_THRESHOLD",
    "LOWER_THRESHOLD",
    "STALE_DATA",
    "FETCH_FAILURE",
]


class AlertRuleCreateRequest(BaseModel):
    """Creación de regla de alerta privada."""

    name: str = Field(min_length=2, max_length=120)
    rule_type: AlertRuleType
    metric_unit: Literal["USD_OZ", "BOB_GRAM", "PCT", "COUNT"] = "USD_OZ"
    purity_factor: Decimal | None = Field(default=None, gt=0, le=1)
    threshold_value: Decimal = Field(ge=0)
    hysteresis_value: Decimal = Field(default=Decimal("0"), ge=0)
    cooldown_minutes: int = Field(default=60, ge=0, le=10080)


class AlertRuleUpdateRequest(BaseModel):
    """Actualización parcial de regla de alerta."""

    is_enabled: bool | None = None
    threshold_value: Decimal | None = Field(default=None, ge=0)
    hysteresis_value: Decimal | None = Field(default=None, ge=0)
    cooldown_minutes: int | None = Field(default=None, ge=0, le=10080)


class AlertRuleOut(BaseModel):
    """Regla de alerta de la empresa."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    rule_type: str
    metric_unit: str
    purity_factor: Decimal | None
    threshold_value: Decimal
    hysteresis_value: Decimal
    cooldown_minutes: int
    trigger_state: str
    is_enabled: bool
    last_triggered_at_utc: datetime | None
    created_at: datetime


class AlertEventOut(BaseModel):
    """Evento de alerta generado para la empresa."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    rule_id: UUID
    market_quote_id: UUID | None
    triggered_value: Decimal
    message: str
    triggered_at_utc: datetime
    is_read: bool
    read_at_utc: datetime | None
    read_by_user_id: UUID | None
