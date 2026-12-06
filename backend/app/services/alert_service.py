"""Servicio de reglas y eventos de alertas internas por empresa."""

from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.db.session import open_global_session, open_tenant_session
from app.repositories.alert_repository import AlertRepository
from app.repositories.audit_repository import AuditRepository
from app.repositories.exchange_rate_repository import ExchangeRateRepository
from app.repositories.market_quote_repository import MarketQuoteRepository
from app.repositories.tenant_exchange_rate_repository import TenantExchangeRateRepository
from app.schemas.alerts import (
    AlertEventOut,
    AlertRuleCreateRequest,
    AlertRuleOut,
    AlertRuleUpdateRequest,
)
from app.services.alert_evaluator import AlertEvaluationContext, evaluate_alert_rule
from app.services.plan_guard import enforce_alert_limit
from app.services.pricing_math import compute_gram_bob, compute_gram_usd
from app.services.staleness import evaluate_quote_freshness


class AlertService:
    """Gestiona reglas privadas, bandeja interna y evaluación multi-tenant."""

    def __init__(
        self,
        *,
        alert_repo: AlertRepository | None = None,
        quote_repo: MarketQuoteRepository | None = None,
        official_repo: ExchangeRateRepository | None = None,
        tenant_rate_repo: TenantExchangeRateRepository | None = None,
        audit_repo: AuditRepository | None = None,
    ) -> None:
        self._alert_repo = alert_repo or AlertRepository()
        self._quote_repo = quote_repo or MarketQuoteRepository()
        self._official_repo = official_repo or ExchangeRateRepository()
        self._tenant_rate_repo = tenant_rate_repo or TenantExchangeRateRepository()
        self._audit_repo = audit_repo or AuditRepository()

    def list_rules(self, *, tenant_id: UUID) -> list[AlertRuleOut]:
        with open_tenant_session(tenant_id) as session:
            rows = self._alert_repo.list_rules(session, tenant_id=tenant_id)
            return [AlertRuleOut.model_validate(r) for r in rows]

    def create_rule(
        self,
        *,
        tenant_id: UUID,
        actor_user_id: UUID,
        payload: AlertRuleCreateRequest,
        ip_address: str | None = None,
    ) -> AlertRuleOut:
        with open_tenant_session(tenant_id) as session:
            enforce_alert_limit(session, tenant_id)
            rule = self._alert_repo.create_rule(
                session,
                tenant_id=tenant_id,
                created_by_user_id=actor_user_id,
                name=payload.name,
                rule_type=payload.rule_type,
                metric_unit=payload.metric_unit,
                purity_factor=payload.purity_factor,
                threshold_value=payload.threshold_value,
                hysteresis_value=payload.hysteresis_value,
                cooldown_minutes=payload.cooldown_minutes,
            )
            self._audit_repo.record(
                session,
                tenant_id=tenant_id,
                actor_user_id=actor_user_id,
                action="TENANT_ALERT_RULE_CREATED",
                entity_type="tenant_alert_rules",
                entity_id=rule.id,
                after_state={
                    "name": rule.name,
                    "rule_type": rule.rule_type,
                    "threshold_value": str(rule.threshold_value),
                },
                ip_address=ip_address,
            )
            return AlertRuleOut.model_validate(rule)

    def update_rule(
        self,
        *,
        tenant_id: UUID,
        actor_user_id: UUID,
        rule_id: UUID,
        payload: AlertRuleUpdateRequest,
        ip_address: str | None = None,
    ) -> AlertRuleOut:
        with open_tenant_session(tenant_id) as session:
            rule = self._alert_repo.get_rule(session, tenant_id=tenant_id, rule_id=rule_id)
            if rule is None:
                raise NotFoundError("Regla de alerta no encontrada")

            before_state = {
                "is_enabled": rule.is_enabled,
                "threshold_value": str(rule.threshold_value),
            }
            if payload.is_enabled is not None:
                rule.is_enabled = payload.is_enabled
            if payload.threshold_value is not None:
                rule.threshold_value = payload.threshold_value
            if payload.hysteresis_value is not None:
                rule.hysteresis_value = payload.hysteresis_value
            if payload.cooldown_minutes is not None:
                rule.cooldown_minutes = payload.cooldown_minutes
            session.flush()

            self._audit_repo.record(
                session,
                tenant_id=tenant_id,
                actor_user_id=actor_user_id,
                action="TENANT_ALERT_RULE_UPDATED",
                entity_type="tenant_alert_rules",
                entity_id=rule.id,
                before_state=before_state,
                after_state={
                    "is_enabled": rule.is_enabled,
                    "threshold_value": str(rule.threshold_value),
                },
                ip_address=ip_address,
            )
            return AlertRuleOut.model_validate(rule)

    def delete_rule(
        self,
        *,
        tenant_id: UUID,
        actor_user_id: UUID,
        rule_id: UUID,
        ip_address: str | None = None,
    ) -> None:
        with open_tenant_session(tenant_id) as session:
            rule = self._alert_repo.get_rule(session, tenant_id=tenant_id, rule_id=rule_id)
            if rule is None:
                raise NotFoundError("Regla de alerta no encontrada")
            self._audit_repo.record(
                session,
                tenant_id=tenant_id,
                actor_user_id=actor_user_id,
                action="TENANT_ALERT_RULE_DELETED",
                entity_type="tenant_alert_rules",
                entity_id=rule.id,
                before_state={"name": rule.name, "rule_type": rule.rule_type},
                ip_address=ip_address,
            )
            self._alert_repo.delete_rule(session, rule)

    def list_events(
        self,
        *,
        tenant_id: UUID,
        unread_only: bool = False,
        limit: int = 100,
    ) -> list[AlertEventOut]:
        with open_tenant_session(tenant_id) as session:
            rows = self._alert_repo.list_events(
                session, tenant_id=tenant_id, unread_only=unread_only, limit=limit
            )
            return [AlertEventOut.model_validate(e) for e in rows]

    def mark_event_read(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        event_id: UUID,
    ) -> AlertEventOut:
        with open_tenant_session(tenant_id) as session:
            event = self._alert_repo.get_event(session, tenant_id=tenant_id, event_id=event_id)
            if event is None:
                raise NotFoundError("Evento de alerta no encontrado")
            if not event.is_read:
                event.is_read = True
                event.read_at_utc = datetime.now(UTC)
                event.read_by_user_id = user_id
                session.flush()
            return AlertEventOut.model_validate(event)

    def _resolve_tenant_bob_rate(self, *, session, tenant_id: UUID) -> Decimal | None:
        settings_row = self._tenant_rate_repo.get_pricing_settings(session, tenant_id=tenant_id)
        mode = settings_row.default_exchange_rate_mode if settings_row else "OFFICIAL_BCB"
        if mode == "OFFICIAL_BCB":
            off = self._official_repo.get_latest_official_rate(session)
            return off.official_rate if off else None
        if settings_row and settings_row.active_tenant_exchange_rate_id:
            rate = self._tenant_rate_repo.get_rate_by_id(
                session,
                tenant_id=tenant_id,
                rate_id=settings_row.active_tenant_exchange_rate_id,
            )
            if rate is not None and rate.rate_type == mode:
                return rate.rate_bob_per_usd
        fallback = self._tenant_rate_repo.get_latest_active_by_type(
            session, tenant_id=tenant_id, rate_type=mode
        )
        return fallback.rate_bob_per_usd if fallback else None

    def evaluate_all_tenants(self, *, now_utc: datetime | None = None) -> int:
        """Evalúa reglas de todas las empresas activas en transacciones RLS aisladas."""
        cfg = get_settings()
        now = (now_utc or datetime.now(UTC)).astimezone(UTC)

        with open_global_session() as g_session:
            quote = self._quote_repo.get_latest_quote(g_session, symbol="XAUUSD")
            if quote is None:
                return 0
            provider = self._quote_repo.get_provider_by_code(g_session, cfg.gold_quote_provider)
            consecutive_failures = 0
            if provider is not None:
                recent_fetches = self._quote_repo.list_recent_fetches(
                    g_session, provider_id=provider.id, limit=10
                )
                for f in recent_fetches:
                    if f.status in ("FAILED", "RATE_LIMITED", "CIRCUIT_OPEN"):
                        consecutive_failures += 1
                    else:
                        break

            freshness = evaluate_quote_freshness(
                captured_at_utc=quote.captured_at_utc,
                now_utc=now,
                stale_threshold_seconds=cfg.stale_threshold_seconds,
            )
            tenant_ids = self._alert_repo.list_active_tenant_ids_for_worker(g_session)
            quote_id = quote.id
            price_oz_usd = quote.price_oz_usd
            change_abs_usd = quote.change_abs_usd
            change_pct = quote.change_pct
            is_stale = freshness.is_stale

        gram_usd = compute_gram_usd(price_oz_usd)
        events_created = 0

        for tenant_id in tenant_ids:
            with open_tenant_session(tenant_id) as t_session:
                rules = self._alert_repo.list_enabled_rules(t_session, tenant_id=tenant_id)
                if not rules:
                    continue

                bob_rate = self._resolve_tenant_bob_rate(session=t_session, tenant_id=tenant_id)
                gram_bob_24k = (
                    compute_gram_bob(gram_usd, bob_rate) if bob_rate is not None else Decimal("0")
                )

                ctx = AlertEvaluationContext(
                    price_oz_usd=price_oz_usd,
                    gram_bob_24k=gram_bob_24k,
                    change_abs_usd=change_abs_usd,
                    change_pct=change_pct,
                    is_stale=is_stale,
                    consecutive_failures=consecutive_failures,
                    now_utc=now,
                )

                for rule in rules:
                    if rule.metric_unit == "BOB_GRAM" and bob_rate is None:
                        continue
                    outcome = evaluate_alert_rule(
                        rule_name=rule.name,
                        rule_type=rule.rule_type,
                        metric_unit=rule.metric_unit,
                        purity_factor=rule.purity_factor,
                        threshold_value=rule.threshold_value,
                        hysteresis_value=rule.hysteresis_value,
                        cooldown_minutes=rule.cooldown_minutes,
                        current_trigger_state=rule.trigger_state,
                        last_triggered_at_utc=rule.last_triggered_at_utc,
                        ctx=ctx,
                    )
                    if outcome.next_trigger_state != rule.trigger_state:
                        rule.trigger_state = outcome.next_trigger_state
                    if outcome.should_fire and outcome.message is not None:
                        rule.last_triggered_at_utc = now
                        self._alert_repo.create_event(
                            t_session,
                            tenant_id=tenant_id,
                            rule_id=rule.id,
                            market_quote_id=quote_id,
                            triggered_value=outcome.metric_value,
                            message=outcome.message,
                            triggered_at_utc=now,
                        )
                        events_created += 1

        return events_created
