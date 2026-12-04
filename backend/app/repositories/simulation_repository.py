"""Repositorio de simulaciones comerciales privadas bajo aislamiento RLS."""

from decimal import Decimal
from uuid import UUID

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.models.tenant_models import TenantSimulation


class SimulationRepository:
    """Acceso a datos para `tenant_simulations`."""

    def create(
        self,
        session: Session,
        *,
        tenant_id: UUID,
        created_by_user_id: UUID,
        operation_side: str,
        city_context: str,
        weight_grams: Decimal,
        karat_code: str | None,
        purity_factor_used: Decimal,
        purity_source: str,
        market_quote_id: UUID,
        spot_oz_usd: Decimal,
        exchange_rate_type: str,
        exchange_rate_used: Decimal,
        official_exchange_rate_id: UUID | None,
        tenant_exchange_rate_id: UUID | None,
        theoretical_gram_bob: Decimal,
        pure_equivalent_grams: Decimal,
        margin_pct: Decimal,
        total_bob: Decimal,
        notes: str | None,
    ) -> TenantSimulation:
        row = TenantSimulation(
            tenant_id=tenant_id,
            created_by_user_id=created_by_user_id,
            operation_side=operation_side,
            city_context=city_context,
            weight_grams=weight_grams,
            karat_code=karat_code,
            purity_factor_used=purity_factor_used,
            purity_source=purity_source,
            market_quote_id=market_quote_id,
            spot_oz_usd=spot_oz_usd,
            exchange_rate_type=exchange_rate_type,
            exchange_rate_used=exchange_rate_used,
            official_exchange_rate_id=official_exchange_rate_id,
            tenant_exchange_rate_id=tenant_exchange_rate_id,
            theoretical_gram_bob=theoretical_gram_bob,
            pure_equivalent_grams=pure_equivalent_grams,
            margin_pct=margin_pct,
            total_bob=total_bob,
            notes=notes.strip() if notes else None,
        )
        session.add(row)
        session.flush()
        return row

    def list_simulations(
        self,
        session: Session,
        *,
        tenant_id: UUID,
        operation_side: str | None = None,
        city_context: str | None = None,
        limit: int = 100,
    ) -> list[TenantSimulation]:
        stmt = select(TenantSimulation).where(TenantSimulation.tenant_id == tenant_id)
        if operation_side:
            stmt = stmt.where(TenantSimulation.operation_side == operation_side)
        if city_context:
            stmt = stmt.where(TenantSimulation.city_context == city_context)
        stmt = stmt.order_by(desc(TenantSimulation.created_at_utc)).limit(limit)
        return list(session.scalars(stmt).all())
