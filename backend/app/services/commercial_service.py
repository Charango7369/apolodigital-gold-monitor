"""Servicio de calculadora de pureza, simulador comercial e informes CSV."""

import csv
import io
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.db.session import open_tenant_session
from app.repositories.audit_repository import AuditRepository
from app.repositories.exchange_rate_repository import ExchangeRateRepository
from app.repositories.market_quote_repository import MarketQuoteRepository
from app.repositories.simulation_repository import SimulationRepository
from app.repositories.tenant_exchange_rate_repository import TenantExchangeRateRepository
from app.schemas.commercial import (
    CommercialCalculateRequest,
    CommercialCalculationOut,
    SimulationOut,
)
from app.schemas.pricing import ExchangeRateAppliedOut
from app.services.commercial_math import calculate_commercial_quote, sanitize_csv_cell
from app.services.plan_guard import get_history_cutoff
from app.services.pricing_service import PricingService
from app.services.staleness import evaluate_quote_freshness


class CommercialService:
    """Orquesta M07 Calculadora, M08 Simulador Comercial e informes por empresa."""

    def __init__(
        self,
        *,
        quote_repo: MarketQuoteRepository | None = None,
        official_repo: ExchangeRateRepository | None = None,
        tenant_rate_repo: TenantExchangeRateRepository | None = None,
        sim_repo: SimulationRepository | None = None,
        audit_repo: AuditRepository | None = None,
    ) -> None:
        self._quote_repo = quote_repo or MarketQuoteRepository()
        self._official_repo = official_repo or ExchangeRateRepository()
        self._tenant_rate_repo = tenant_rate_repo or TenantExchangeRateRepository()
        self._sim_repo = sim_repo or SimulationRepository()
        self._audit_repo = audit_repo or AuditRepository()
        self._pricing_resolver = PricingService(
            quote_repo=self._quote_repo,
            official_repo=self._official_repo,
            tenant_rate_repo=self._tenant_rate_repo,
            audit_repo=self._audit_repo,
        )

    def _compute_in_session(
        self,
        *,
        session,
        tenant_id: UUID,
        payload: CommercialCalculateRequest,
    ) -> tuple[CommercialCalculationOut, object]:
        cfg = get_settings()
        quote = self._quote_repo.get_latest_quote(session, symbol="XAUUSD")
        if quote is None:
            raise NotFoundError("No existen cotizaciones XAU/USD registradas")

        pricing_settings = self._tenant_rate_repo.get_pricing_settings(session, tenant_id=tenant_id)
        display_decimals = pricing_settings.display_decimals_bob if pricing_settings else 2

        resolved = self._pricing_resolver._resolve_rate(
            session=session,
            tenant_id=tenant_id,
            settings_row=pricing_settings,
            mode_override=payload.exchange_rate_mode,
        )

        if payload.margin_pct is not None:
            margin_pct = payload.margin_pct
        elif pricing_settings is not None:
            margin_pct = (
                pricing_settings.default_margin_buy_pct
                if payload.operation_side == "BUY"
                else pricing_settings.default_margin_sell_pct
            )
        else:
            margin_pct = Decimal("0")

        calc = calculate_commercial_quote(
            operation_side=payload.operation_side,
            weight_grams=payload.weight_grams,
            spot_oz_usd=quote.price_oz_usd,
            exchange_rate_bob_per_usd=resolved.rate_bob_per_usd,
            karat_code=payload.karat_code,
            measured_purity=payload.measured_purity,
            margin_pct=margin_pct,
            display_decimals=display_decimals,
        )

        freshness = evaluate_quote_freshness(
            captured_at_utc=quote.captured_at_utc,
            now_utc=datetime.now(UTC),
            stale_threshold_seconds=cfg.stale_threshold_seconds,
        )

        out = CommercialCalculationOut(
            quote_id=quote.id,
            spot_oz_usd=quote.price_oz_usd,
            operation_side=payload.operation_side,
            city_context=payload.city_context,
            weight_grams=payload.weight_grams,
            karat_code=calc.karat_code,
            purity_factor_used=calc.purity_factor_used,
            purity_source=calc.purity_source,
            pure_equivalent_grams=calc.pure_equivalent_grams,
            theoretical_gram_bob=calc.theoretical_gram_bob_display,
            theoretical_gram_bob_exact=calc.theoretical_gram_bob_exact,
            base_total_bob=calc.base_total_bob_display,
            margin_pct=calc.margin_pct,
            total_bob=calc.total_bob,
            exchange_rate=ExchangeRateAppliedOut(
                rate_type=resolved.rate_type,  # type: ignore[arg-type]
                rate_bob_per_usd=resolved.rate_bob_per_usd,
                source_label=resolved.source_label,
                official_exchange_rate_id=resolved.official_exchange_rate_id,
                tenant_exchange_rate_id=resolved.tenant_exchange_rate_id,
            ),
            is_stale=freshness.is_stale,
            freshness_status=freshness.freshness_status,
            captured_at_utc=quote.captured_at_utc,
        )
        return out, resolved

    def calculate(
        self,
        *,
        tenant_id: UUID,
        payload: CommercialCalculateRequest,
    ) -> CommercialCalculationOut:
        with open_tenant_session(tenant_id) as session:
            out, _ = self._compute_in_session(
                session=session, tenant_id=tenant_id, payload=payload
            )
            return out

    def create_simulation(
        self,
        *,
        tenant_id: UUID,
        actor_user_id: UUID,
        payload: CommercialCalculateRequest,
        ip_address: str | None = None,
    ) -> SimulationOut:
        with open_tenant_session(tenant_id) as session:
            calc_out, resolved = self._compute_in_session(
                session=session, tenant_id=tenant_id, payload=payload
            )
            row = self._sim_repo.create(
                session,
                tenant_id=tenant_id,
                created_by_user_id=actor_user_id,
                operation_side=calc_out.operation_side,
                city_context=calc_out.city_context,
                weight_grams=calc_out.weight_grams,
                karat_code=calc_out.karat_code,
                purity_factor_used=calc_out.purity_factor_used,
                purity_source=calc_out.purity_source,
                market_quote_id=calc_out.quote_id,
                spot_oz_usd=calc_out.spot_oz_usd,
                exchange_rate_type=resolved.rate_type,
                exchange_rate_used=resolved.rate_bob_per_usd,
                official_exchange_rate_id=resolved.official_exchange_rate_id,
                tenant_exchange_rate_id=resolved.tenant_exchange_rate_id,
                theoretical_gram_bob=calc_out.theoretical_gram_bob_exact,
                pure_equivalent_grams=calc_out.pure_equivalent_grams,
                margin_pct=calc_out.margin_pct,
                total_bob=calc_out.total_bob,
                notes=payload.notes,
            )
            self._audit_repo.record(
                session,
                tenant_id=tenant_id,
                actor_user_id=actor_user_id,
                action="TENANT_SIMULATION_CREATED",
                entity_type="tenant_simulations",
                entity_id=row.id,
                after_state={
                    "operation_side": row.operation_side,
                    "city_context": row.city_context,
                    "weight_grams": str(row.weight_grams),
                    "total_bob": str(row.total_bob),
                },
                ip_address=ip_address,
            )
            return SimulationOut.model_validate(row)

    def list_simulations(
        self,
        *,
        tenant_id: UUID,
        operation_side: str | None = None,
        city_context: str | None = None,
        limit: int = 100,
    ) -> list[SimulationOut]:
        with open_tenant_session(tenant_id) as session:
            cutoff = get_history_cutoff(session, tenant_id)
            rows = self._sim_repo.list_simulations(
                session,
                tenant_id=tenant_id,
                operation_side=operation_side,
                city_context=city_context,
                limit=limit,
            )
            if cutoff is not None:
                rows = [r for r in rows if r.created_at_utc >= cutoff]
            return [SimulationOut.model_validate(r) for r in rows]

    def export_simulations_csv(
        self,
        *,
        tenant_id: UUID,
        operation_side: str | None = None,
        city_context: str | None = None,
    ) -> str:
        simulations = self.list_simulations(
            tenant_id=tenant_id,
            operation_side=operation_side,
            city_context=city_context,
            limit=500,
        )
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "id",
                "created_at_utc",
                "operation_side",
                "city_context",
                "weight_grams",
                "karat_code",
                "purity_factor_used",
                "purity_source",
                "pure_equivalent_grams",
                "spot_oz_usd",
                "exchange_rate_type",
                "exchange_rate_used",
                "theoretical_gram_bob",
                "margin_pct",
                "total_bob",
                "notes",
            ]
        )
        for sim in simulations:
            writer.writerow(
                [
                    str(sim.id),
                    sim.created_at_utc.isoformat(),
                    sim.operation_side,
                    sim.city_context,
                    str(sim.weight_grams),
                    sanitize_csv_cell(sim.karat_code),
                    str(sim.purity_factor_used),
                    sim.purity_source,
                    str(sim.pure_equivalent_grams),
                    str(sim.spot_oz_usd),
                    sim.exchange_rate_type,
                    str(sim.exchange_rate_used),
                    str(sim.theoretical_gram_bob),
                    str(sim.margin_pct),
                    str(sim.total_bob),
                    sanitize_csv_cell(sim.notes),
                ]
            )
        return buf.getvalue()
