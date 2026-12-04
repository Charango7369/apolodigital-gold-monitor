"""Repositorio de reglas y eventos de alertas bajo aislamiento RLS."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import desc, select, text
from sqlalchemy.orm import Session

from app.models.tenant_models import TenantAlertEvent, TenantAlertRule


class AlertRepository:
    """Acceso a datos para `tenant_alert_rules` y `tenant_alert_events`."""

    def list_active_tenant_ids_for_worker(self, session: Session) -> list[UUID]:
        rows = session.execute(
            text("SELECT tenant_id FROM active_tenant_registry WHERE is_active = true")
        ).scalars()
        return list(rows)

    def list_rules(self, session: Session, *, tenant_id: UUID) -> list[TenantAlertRule]:
        stmt = (
            select(TenantAlertRule)
            .where(TenantAlertRule.tenant_id == tenant_id)
            .order_by(desc(TenantAlertRule.created_at))
        )
        return list(session.scalars(stmt).all())

    def list_enabled_rules(self, session: Session, *, tenant_id: UUID) -> list[TenantAlertRule]:
        stmt = select(TenantAlertRule).where(
            TenantAlertRule.tenant_id == tenant_id,
            TenantAlertRule.is_enabled.is_(True),
        )
        return list(session.scalars(stmt).all())

    def get_rule(
        self, session: Session, *, tenant_id: UUID, rule_id: UUID
    ) -> TenantAlertRule | None:
        stmt = select(TenantAlertRule).where(
            TenantAlertRule.tenant_id == tenant_id,
            TenantAlertRule.id == rule_id,
        )
        return session.scalar(stmt)

    def create_rule(
        self,
        session: Session,
        *,
        tenant_id: UUID,
        created_by_user_id: UUID,
        name: str,
        rule_type: str,
        metric_unit: str,
        purity_factor: Decimal | None,
        threshold_value: Decimal,
        hysteresis_value: Decimal,
        cooldown_minutes: int,
    ) -> TenantAlertRule:
        rule = TenantAlertRule(
            tenant_id=tenant_id,
            created_by_user_id=created_by_user_id,
            name=name.strip(),
            rule_type=rule_type,
            metric_unit=metric_unit,
            purity_factor=purity_factor,
            threshold_value=threshold_value,
            hysteresis_value=hysteresis_value,
            cooldown_minutes=cooldown_minutes,
            trigger_state="ARMED",
            is_enabled=True,
        )
        session.add(rule)
        session.flush()
        return rule

    def delete_rule(self, session: Session, rule: TenantAlertRule) -> None:
        session.delete(rule)
        session.flush()

    def create_event(
        self,
        session: Session,
        *,
        tenant_id: UUID,
        rule_id: UUID,
        market_quote_id: UUID | None,
        triggered_value: Decimal,
        message: str,
        triggered_at_utc: datetime,
    ) -> TenantAlertEvent:
        event = TenantAlertEvent(
            tenant_id=tenant_id,
            rule_id=rule_id,
            market_quote_id=market_quote_id,
            triggered_value=triggered_value,
            message=message,
            triggered_at_utc=triggered_at_utc,
            is_read=False,
        )
        session.add(event)
        session.flush()
        return event

    def list_events(
        self,
        session: Session,
        *,
        tenant_id: UUID,
        unread_only: bool = False,
        limit: int = 100,
    ) -> list[TenantAlertEvent]:
        stmt = select(TenantAlertEvent).where(TenantAlertEvent.tenant_id == tenant_id)
        if unread_only:
            stmt = stmt.where(TenantAlertEvent.is_read.is_(False))
        stmt = stmt.order_by(desc(TenantAlertEvent.triggered_at_utc)).limit(limit)
        return list(session.scalars(stmt).all())

    def get_event(
        self, session: Session, *, tenant_id: UUID, event_id: UUID
    ) -> TenantAlertEvent | None:
        stmt = select(TenantAlertEvent).where(
            TenantAlertEvent.tenant_id == tenant_id,
            TenantAlertEvent.id == event_id,
        )
        return session.scalar(stmt)
