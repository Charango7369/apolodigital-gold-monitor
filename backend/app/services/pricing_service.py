"""Servicio de precios en BOB, tipos de cambio por empresa y estadísticas históricas."""

from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from app.core.config import get_settings
from app.core.exceptions import AppError, NotFoundError
from app.db.session import open_tenant_session
from app.models.tenant_models import TenantPricingSetting
from app.repositories.audit_repository import AuditRepository
from app.repositories.exchange_rate_repository import ExchangeRateRepository
from app.repositories.market_quote_repository import MarketQuoteRepository
from app.repositories.tenant_exchange_rate_repository import TenantExchangeRateRepository
from app.schemas.pricing import (
    ConvertedHistoryPointOut,
    CurrentPricingResponse,
    ExchangeRateAppliedOut,
    KaratPriceOut,
    PeriodStatisticsOut,
    PricingHistoryResponse,
    TenantExchangeRateCreateRequest,
    TenantExchangeRateOut,
    TenantExchangeRatesOverviewResponse,
    TenantPricingSettingsUpdateRequest,
)
from app.services.pricing_math import (
    compute_gram_bob,
    compute_gram_usd,
    compute_karat_breakdown,
    round_display,
)
from app.services.staleness import evaluate_quote_freshness


@dataclass(frozen=True, slots=True)
class ResolvedRate:
    """Tipo de cambio resuelto para conversión USD -> BOB."""

    rate_type: str
    rate_bob_per_usd: Decimal
    source_label: str
    official_exchange_rate_id: UUID | None
    tenant_exchange_rate_id: UUID | None


class PricingService:
    """Orquesta conversión USD->BOB, purezas, tasas privadas y estadísticas."""

    def __init__(
        self,
        *,
        quote_repo: MarketQuoteRepository | None = None,
        official_repo: ExchangeRateRepository | None = None,
        tenant_rate_repo: TenantExchangeRateRepository | None = None,
        audit_repo: AuditRepository | None = None,
    ) -> None:
        self._quote_repo = quote_repo or MarketQuoteRepository()
        self._official_repo = official_repo or ExchangeRateRepository()
        self._tenant_rate_repo = tenant_rate_repo or TenantExchangeRateRepository()
        self._audit_repo = audit_repo or AuditRepository()

    def _resolve_rate(
        self,
        *,
        session,
        tenant_id: UUID,
        settings_row: TenantPricingSetting | None,
        mode_override: str | None = None,
    ) -> ResolvedRate:
        mode = mode_override or (
            settings_row.default_exchange_rate_mode if settings_row else "OFFICIAL_BCB"
        )

        if mode == "OFFICIAL_BCB":
            official = self._official_repo.get_latest_official_rate(session)
            if official is None:
                raise NotFoundError("No existe tipo de cambio oficial BCB registrado")
            method_tag = (
                "Carga Manual Oficial"
                if official.ingestion_method == "MANUAL_OVERRIDE"
                else "TCO BCB"
            )
            return ResolvedRate(
                rate_type="OFFICIAL_BCB",
                rate_bob_per_usd=official.official_rate,
                source_label=f"{method_tag} ({official.effective_date.isoformat()})",
                official_exchange_rate_id=official.id,
                tenant_exchange_rate_id=None,
            )

        selected = None
        if (
            mode_override is None
            and settings_row is not None
            and settings_row.active_tenant_exchange_rate_id is not None
        ):
            candidate = self._tenant_rate_repo.get_rate_by_id(
                session,
                tenant_id=tenant_id,
                rate_id=settings_row.active_tenant_exchange_rate_id,
            )
            if candidate is not None and candidate.rate_type == mode:
                selected = candidate

        if selected is None:
            selected = self._tenant_rate_repo.get_latest_active_by_type(
                session, tenant_id=tenant_id, rate_type=mode
            )

        if selected is None:
            raise NotFoundError(
                f"No existe una tasa privada activa configurada para el modo {mode}"
            )

        return ResolvedRate(
            rate_type=selected.rate_type,
            rate_bob_per_usd=selected.rate_bob_per_usd,
            source_label=selected.label,
            official_exchange_rate_id=None,
            tenant_exchange_rate_id=selected.id,
        )

    def get_current_pricing(
        self,
        *,
        tenant_id: UUID,
        mode_override: str | None = None,
        measured_purity: Decimal | None = None,
    ) -> CurrentPricingResponse:
        cfg = get_settings()
        with open_tenant_session(tenant_id) as session:
            quote = self._quote_repo.get_latest_quote(session, symbol="XAUUSD")
            if quote is None:
                raise NotFoundError("No existen cotizaciones XAU/USD registradas")

            pricing_settings = self._tenant_rate_repo.get_pricing_settings(
                session, tenant_id=tenant_id
            )
            display_decimals = pricing_settings.display_decimals_bob if pricing_settings else 2
            resolved = self._resolve_rate(
                session=session,
                tenant_id=tenant_id,
                settings_row=pricing_settings,
                mode_override=mode_override,
            )

            gram_usd_exact, gram_bob_exact, breakdown = compute_karat_breakdown(
                price_oz_usd=quote.price_oz_usd,
                exchange_rate_bob_per_usd=resolved.rate_bob_per_usd,
                measured_purity=measured_purity,
                display_decimals=display_decimals,
            )

            freshness = evaluate_quote_freshness(
                captured_at_utc=quote.captured_at_utc,
                now_utc=datetime.now(UTC),
                stale_threshold_seconds=cfg.stale_threshold_seconds,
            )

            return CurrentPricingResponse(
                quote_id=quote.id,
                symbol=quote.symbol,
                price_oz_usd=quote.price_oz_usd,
                bid_oz_usd=quote.bid_oz_usd,
                ask_oz_usd=quote.ask_oz_usd,
                gram_usd=round_display(gram_usd_exact, display_decimals),
                gram_usd_exact=gram_usd_exact,
                gram_bob_24k=round_display(gram_bob_exact, display_decimals),
                gram_bob_24k_exact=gram_bob_exact,
                exchange_rate=ExchangeRateAppliedOut(
                    rate_type=resolved.rate_type,  # type: ignore[arg-type]
                    rate_bob_per_usd=resolved.rate_bob_per_usd,
                    source_label=resolved.source_label,
                    official_exchange_rate_id=resolved.official_exchange_rate_id,
                    tenant_exchange_rate_id=resolved.tenant_exchange_rate_id,
                ),
                karat_breakdown=[
                    KaratPriceOut(
                        code=item.code,
                        purity_factor=item.purity_factor,
                        is_measured=item.is_measured,
                        price_bob_per_gram=item.price_bob_per_gram_display,
                        price_bob_per_gram_exact=item.price_bob_per_gram_exact,
                    )
                    for item in breakdown
                ],
                age_seconds=freshness.age_seconds,
                is_stale=freshness.is_stale,
                market_status=freshness.market_status,
                freshness_status=freshness.freshness_status,
                captured_at_utc=quote.captured_at_utc,
            )

    def get_history_and_stats(
        self,
        *,
        tenant_id: UUID,
        limit: int = 100,
        mode_override: str | None = None,
    ) -> PricingHistoryResponse:
        with open_tenant_session(tenant_id) as session:
            quotes_desc = self._quote_repo.list_quotes(session, symbol="XAUUSD", limit=limit)
            if not quotes_desc:
                raise NotFoundError("No existen cotizaciones históricas registradas")

            pricing_settings = self._tenant_rate_repo.get_pricing_settings(
                session, tenant_id=tenant_id
            )
            display_decimals = pricing_settings.display_decimals_bob if pricing_settings else 2
            resolved = self._resolve_rate(
                session=session,
                tenant_id=tenant_id,
                settings_row=pricing_settings,
                mode_override=mode_override,
            )

            quotes_asc = list(reversed(quotes_desc))
            points: list[ConvertedHistoryPointOut] = []
            oz_values: list[Decimal] = []
            bob_values: list[Decimal] = []

            for q in quotes_asc:
                g_usd = compute_gram_usd(q.price_oz_usd)
                g_bob = compute_gram_bob(g_usd, resolved.rate_bob_per_usd)
                oz_values.append(q.price_oz_usd)
                bob_values.append(g_bob)
                points.append(
                    ConvertedHistoryPointOut(
                        quote_id=q.id,
                        captured_at_utc=q.captured_at_utc,
                        price_oz_usd=q.price_oz_usd,
                        gram_usd=round_display(g_usd, display_decimals),
                        gram_bob_24k=round_display(g_bob, display_decimals),
                        change_abs_usd=q.change_abs_usd,
                        change_pct=q.change_pct,
                    )
                )

            count = Decimal(len(oz_values))
            first_oz = oz_values[0]
            last_oz = oz_values[-1]
            period_abs = round_display(last_oz - first_oz, 4)
            period_pct = (
                round_display(((last_oz - first_oz) / first_oz) * Decimal("100"), 4)
                if first_oz > 0
                else Decimal("0")
            )

            stats = PeriodStatisticsOut(
                sample_count=len(oz_values),
                min_oz_usd=min(oz_values),
                max_oz_usd=max(oz_values),
                avg_oz_usd=round_display(sum(oz_values) / count, 4),
                min_gram_bob_24k=round_display(min(bob_values), display_decimals),
                max_gram_bob_24k=round_display(max(bob_values), display_decimals),
                avg_gram_bob_24k=round_display(sum(bob_values) / count, display_decimals),
                period_change_abs_usd=period_abs,
                period_change_pct=period_pct,
            )

            return PricingHistoryResponse(
                exchange_rate=ExchangeRateAppliedOut(
                    rate_type=resolved.rate_type,  # type: ignore[arg-type]
                    rate_bob_per_usd=resolved.rate_bob_per_usd,
                    source_label=resolved.source_label,
                    official_exchange_rate_id=resolved.official_exchange_rate_id,
                    tenant_exchange_rate_id=resolved.tenant_exchange_rate_id,
                ),
                statistics=stats,
                points=points,
            )

    def get_exchange_rates_overview(
        self, *, tenant_id: UUID
    ) -> TenantExchangeRatesOverviewResponse:
        with open_tenant_session(tenant_id) as session:
            settings_row = self._tenant_rate_repo.get_pricing_settings(
                session, tenant_id=tenant_id
            )
            rates = self._tenant_rate_repo.list_rates(session, tenant_id=tenant_id)
            return TenantExchangeRatesOverviewResponse(
                default_exchange_rate_mode=(
                    settings_row.default_exchange_rate_mode if settings_row else "OFFICIAL_BCB"
                ),
                active_tenant_exchange_rate_id=(
                    settings_row.active_tenant_exchange_rate_id if settings_row else None
                ),
                default_margin_buy_pct=(
                    settings_row.default_margin_buy_pct if settings_row else Decimal("0")
                ),
                default_margin_sell_pct=(
                    settings_row.default_margin_sell_pct if settings_row else Decimal("0")
                ),
                display_decimals_bob=(settings_row.display_decimals_bob if settings_row else 2),
                rates=[TenantExchangeRateOut.model_validate(r) for r in rates],
            )

    def create_tenant_exchange_rate(
        self,
        *,
        tenant_id: UUID,
        actor_user_id: UUID,
        payload: TenantExchangeRateCreateRequest,
        ip_address: str | None = None,
    ) -> TenantExchangeRateOut:
        with open_tenant_session(tenant_id) as session:
            created = self._tenant_rate_repo.create_rate(
                session,
                tenant_id=tenant_id,
                rate_type=payload.rate_type,
                label=payload.label,
                rate_bob_per_usd=payload.rate_bob_per_usd,
                spread_pct=payload.spread_pct,
                created_by_user_id=actor_user_id,
                activate=payload.activate,
            )
            self._audit_repo.record(
                session,
                tenant_id=tenant_id,
                actor_user_id=actor_user_id,
                action="TENANT_EXCHANGE_RATE_CREATED",
                entity_type="tenant_exchange_rates",
                entity_id=created.id,
                after_state={
                    "rate_type": created.rate_type,
                    "label": created.label,
                    "rate_bob_per_usd": str(created.rate_bob_per_usd),
                    "is_active": created.is_active,
                },
                ip_address=ip_address,
            )
            return TenantExchangeRateOut.model_validate(created)

    def update_pricing_settings(
        self,
        *,
        tenant_id: UUID,
        actor_user_id: UUID,
        payload: TenantPricingSettingsUpdateRequest,
        ip_address: str | None = None,
    ) -> TenantExchangeRatesOverviewResponse:
        with open_tenant_session(tenant_id) as session:
            settings_row = self._tenant_rate_repo.get_pricing_settings(
                session, tenant_id=tenant_id
            )
            if settings_row is None:
                raise NotFoundError("Configuración comercial de empresa no encontrada")

            if payload.active_tenant_exchange_rate_id is not None:
                rate = self._tenant_rate_repo.get_rate_by_id(
                    session,
                    tenant_id=tenant_id,
                    rate_id=payload.active_tenant_exchange_rate_id,
                )
                if rate is None:
                    raise AppError(
                        "La tasa privada seleccionada no pertenece a esta empresa",
                        code="invalid_tenant_exchange_rate",
                    )

            before_state = {
                "default_exchange_rate_mode": settings_row.default_exchange_rate_mode,
                "active_tenant_exchange_rate_id": (
                    str(settings_row.active_tenant_exchange_rate_id)
                    if settings_row.active_tenant_exchange_rate_id
                    else None
                ),
                "default_margin_buy_pct": str(settings_row.default_margin_buy_pct),
                "default_margin_sell_pct": str(settings_row.default_margin_sell_pct),
                "display_decimals_bob": settings_row.display_decimals_bob,
            }

            settings_row.default_exchange_rate_mode = payload.default_exchange_rate_mode
            settings_row.active_tenant_exchange_rate_id = payload.active_tenant_exchange_rate_id
            settings_row.default_margin_buy_pct = payload.default_margin_buy_pct
            settings_row.default_margin_sell_pct = payload.default_margin_sell_pct
            settings_row.display_decimals_bob = payload.display_decimals_bob
            settings_row.updated_by_user_id = actor_user_id
            session.flush()

            after_state = {
                "default_exchange_rate_mode": settings_row.default_exchange_rate_mode,
                "active_tenant_exchange_rate_id": (
                    str(settings_row.active_tenant_exchange_rate_id)
                    if settings_row.active_tenant_exchange_rate_id
                    else None
                ),
                "default_margin_buy_pct": str(settings_row.default_margin_buy_pct),
                "default_margin_sell_pct": str(settings_row.default_margin_sell_pct),
                "display_decimals_bob": settings_row.display_decimals_bob,
            }
            self._audit_repo.record(
                session,
                tenant_id=tenant_id,
                actor_user_id=actor_user_id,
                action="TENANT_PRICING_SETTINGS_UPDATED",
                entity_type="tenant_pricing_settings",
                entity_id=settings_row.id,
                before_state=before_state,
                after_state=after_state,
                ip_address=ip_address,
            )

        return self.get_exchange_rates_overview(tenant_id=tenant_id)
