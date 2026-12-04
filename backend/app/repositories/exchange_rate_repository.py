"""Repositorio global de tasas oficiales USD/BOB (BCB y carga manual administrada)."""

from datetime import date, datetime
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import desc, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.models.global_models import OfficialExchangeRate


class ExchangeRateRepository:
    """Acceso a datos para `official_exchange_rates`."""

    def get_latest_official_rate(
        self,
        session: Session,
        *,
        source_code: str = "BCB",
        currency_pair: str = "USD_BOB",
    ) -> OfficialExchangeRate | None:
        stmt = (
            select(OfficialExchangeRate)
            .where(
                OfficialExchangeRate.source_code == source_code,
                OfficialExchangeRate.currency_pair == currency_pair,
            )
            .order_by(
                desc(OfficialExchangeRate.effective_date),
                desc(OfficialExchangeRate.captured_at_utc),
            )
            .limit(1)
        )
        return session.scalar(stmt)

    def get_by_date(
        self,
        session: Session,
        *,
        effective_date: date,
        source_code: str = "BCB",
        currency_pair: str = "USD_BOB",
    ) -> OfficialExchangeRate | None:
        stmt = select(OfficialExchangeRate).where(
            OfficialExchangeRate.source_code == source_code,
            OfficialExchangeRate.currency_pair == currency_pair,
            OfficialExchangeRate.effective_date == effective_date,
        )
        return session.scalar(stmt)

    def upsert_official_rate(
        self,
        session: Session,
        *,
        effective_date: date,
        official_rate: Decimal,
        buy_rate: Decimal | None,
        sell_rate: Decimal | None,
        table_number: str | None,
        ingestion_method: str,
        captured_at_utc: datetime,
        source_code: str = "BCB",
        currency_pair: str = "USD_BOB",
    ) -> OfficialExchangeRate:
        """Inserta o actualiza tasa oficial; MANUAL_OVERRIDE tiene precedencia sobre BCB_AUTO."""
        existing = self.get_by_date(
            session,
            effective_date=effective_date,
            source_code=source_code,
            currency_pair=currency_pair,
        )
        if (
            existing is not None
            and existing.ingestion_method == "MANUAL_OVERRIDE"
            and ingestion_method == "BCB_AUTO"
        ):
            return existing

        stmt = (
            pg_insert(OfficialExchangeRate)
            .values(
                id=uuid4(),
                source_code=source_code,
                currency_pair=currency_pair,
                effective_date=effective_date,
                official_rate=official_rate,
                buy_rate=buy_rate,
                sell_rate=sell_rate,
                table_number=table_number,
                ingestion_method=ingestion_method,
                captured_at_utc=captured_at_utc,
            )
            .on_conflict_do_update(
                constraint="uq_official_exchange_rates_source_pair_date",
                set_={
                    "official_rate": official_rate,
                    "buy_rate": buy_rate,
                    "sell_rate": sell_rate,
                    "table_number": table_number,
                    "ingestion_method": ingestion_method,
                    "captured_at_utc": captured_at_utc,
                },
            )
            .returning(OfficialExchangeRate.id)
        )
        rate_id = session.execute(stmt).scalar_one()
        row = session.get(OfficialExchangeRate, rate_id, populate_existing=True)
        assert row is not None
        return row

    def list_official_rates(
        self,
        session: Session,
        *,
        source_code: str = "BCB",
        currency_pair: str = "USD_BOB",
        limit: int = 30,
    ) -> list[OfficialExchangeRate]:
        stmt = (
            select(OfficialExchangeRate)
            .where(
                OfficialExchangeRate.source_code == source_code,
                OfficialExchangeRate.currency_pair == currency_pair,
            )
            .order_by(desc(OfficialExchangeRate.effective_date))
            .limit(limit)
        )
        return list(session.scalars(stmt).all())
