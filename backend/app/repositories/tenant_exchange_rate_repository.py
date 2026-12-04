"""Repositorio de tipos de cambio y configuración comercial privada por empresa (RLS)."""

from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.models.tenant_models import TenantExchangeRate, TenantPricingSetting


class TenantExchangeRateRepository:
    """Operaciones sobre `tenant_exchange_rates` y `tenant_pricing_settings` bajo RLS."""

    def list_rates(self, session: Session, *, tenant_id: UUID) -> list[TenantExchangeRate]:
        stmt = (
            select(TenantExchangeRate)
            .where(TenantExchangeRate.tenant_id == tenant_id)
            .order_by(desc(TenantExchangeRate.effective_from_utc))
        )
        return list(session.scalars(stmt).all())

    def get_rate_by_id(
        self,
        session: Session,
        *,
        tenant_id: UUID,
        rate_id: UUID,
    ) -> TenantExchangeRate | None:
        stmt = select(TenantExchangeRate).where(
            TenantExchangeRate.tenant_id == tenant_id,
            TenantExchangeRate.id == rate_id,
        )
        return session.scalar(stmt)

    def get_latest_active_by_type(
        self,
        session: Session,
        *,
        tenant_id: UUID,
        rate_type: str,
    ) -> TenantExchangeRate | None:
        stmt = (
            select(TenantExchangeRate)
            .where(
                TenantExchangeRate.tenant_id == tenant_id,
                TenantExchangeRate.rate_type == rate_type,
                TenantExchangeRate.is_active.is_(True),
            )
            .order_by(desc(TenantExchangeRate.effective_from_utc))
            .limit(1)
        )
        return session.scalar(stmt)

    def create_rate(
        self,
        session: Session,
        *,
        tenant_id: UUID,
        rate_type: str,
        label: str,
        rate_bob_per_usd: Decimal,
        spread_pct: Decimal | None,
        created_by_user_id: UUID,
        activate: bool = True,
    ) -> TenantExchangeRate:
        now = datetime.now(UTC)
        if activate:
            prev_active = self.get_latest_active_by_type(
                session, tenant_id=tenant_id, rate_type=rate_type
            )
            if prev_active is not None:
                prev_active.is_active = False
                prev_active.effective_to_utc = now

        row = TenantExchangeRate(
            tenant_id=tenant_id,
            rate_type=rate_type,
            label=label.strip(),
            rate_bob_per_usd=rate_bob_per_usd,
            spread_pct=spread_pct,
            effective_from_utc=now,
            is_active=activate,
            created_by_user_id=created_by_user_id,
        )
        session.add(row)
        session.flush()
        return row

    def get_pricing_settings(
        self,
        session: Session,
        *,
        tenant_id: UUID,
    ) -> TenantPricingSetting | None:
        stmt = select(TenantPricingSetting).where(TenantPricingSetting.tenant_id == tenant_id)
        return session.scalar(stmt)
