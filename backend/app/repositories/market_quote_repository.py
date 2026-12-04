"""Repositorio global de cotizaciones internacionales y auditoría de ejecuciones."""

from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import desc, extract, func, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.models.global_models import MarketQuote, MarketQuoteFetch, Provider


class MarketQuoteRepository:
    """Acceso a datos para proveedores, ejecuciones y cotizaciones XAU/USD."""

    def try_advisory_xact_lock(self, session: Session, lock_id: int) -> bool:
        """Intenta adquirir un bloqueo transaccional distribuido en PostgreSQL."""
        result = session.execute(
            text("SELECT pg_try_advisory_xact_lock(:lock_id)"),
            {"lock_id": lock_id},
        ).scalar_one()
        return bool(result)

    def get_provider_by_code(self, session: Session, code: str) -> Provider | None:
        stmt = select(Provider).where(Provider.code == code)
        return session.scalar(stmt)

    def has_successful_fetch_in_bucket(
        self,
        session: Session,
        *,
        provider_id: UUID,
        bucket_utc: datetime,
    ) -> bool:
        stmt = (
            select(MarketQuoteFetch.id)
            .where(
                MarketQuoteFetch.provider_id == provider_id,
                MarketQuoteFetch.bucket_utc == bucket_utc,
                MarketQuoteFetch.status.in_(("SUCCESS_NEW", "SUCCESS_UNCHANGED")),
            )
            .limit(1)
        )
        return session.scalar(stmt) is not None

    def insert_success_fetch_idempotent(
        self,
        session: Session,
        *,
        provider_id: UUID,
        bucket_utc: datetime,
        status: str,
        http_status: int,
        latency_ms: int,
        raw_payload: dict,
        fetched_at_utc: datetime,
    ) -> UUID | None:
        """Inserta fetch exitoso de forma idempotente por (provider_id, bucket_utc)."""
        fetch_id = uuid4()
        stmt = (
            pg_insert(MarketQuoteFetch)
            .values(
                id=fetch_id,
                provider_id=provider_id,
                bucket_utc=bucket_utc,
                status=status,
                http_status=http_status,
                latency_ms=latency_ms,
                raw_payload=raw_payload,
                fetched_at_utc=fetched_at_utc,
            )
            .on_conflict_do_nothing(
                index_elements=["provider_id", "bucket_utc"],
                index_where=text("status IN ('SUCCESS_NEW', 'SUCCESS_UNCHANGED')"),
            )
            .returning(MarketQuoteFetch.id)
        )
        return session.execute(stmt).scalar_one_or_none()

    def record_non_success_fetch(
        self,
        session: Session,
        *,
        provider_id: UUID,
        bucket_utc: datetime,
        status: str,
        http_status: int | None,
        error_message: str,
        fetched_at_utc: datetime,
    ) -> MarketQuoteFetch:
        fetch = MarketQuoteFetch(
            id=uuid4(),
            provider_id=provider_id,
            bucket_utc=bucket_utc,
            status=status,
            http_status=http_status,
            error_message=error_message,
            fetched_at_utc=fetched_at_utc,
        )
        session.add(fetch)
        session.flush()
        return fetch

    def insert_market_quote(
        self,
        session: Session,
        *,
        provider_id: UUID,
        fetch_id: UUID,
        symbol: str,
        currency: str,
        price_oz_usd: Decimal,
        bid_oz_usd: Decimal | None,
        ask_oz_usd: Decimal | None,
        high_oz_usd: Decimal | None,
        low_oz_usd: Decimal | None,
        change_abs_usd: Decimal | None,
        change_pct: Decimal | None,
        change_source: str,
        provider_http_date_utc: datetime | None,
        captured_at_utc: datetime,
    ) -> MarketQuote:
        quote = MarketQuote(
            id=uuid4(),
            provider_id=provider_id,
            fetch_id=fetch_id,
            symbol=symbol,
            currency=currency,
            price_oz_usd=price_oz_usd,
            bid_oz_usd=bid_oz_usd,
            ask_oz_usd=ask_oz_usd,
            high_oz_usd=high_oz_usd,
            low_oz_usd=low_oz_usd,
            change_abs_usd=change_abs_usd,
            change_pct=change_pct,
            change_source=change_source,
            provider_http_date_utc=provider_http_date_utc,
            captured_at_utc=captured_at_utc,
        )
        session.add(quote)
        session.flush()
        return quote

    def get_latest_quote(self, session: Session, symbol: str = "XAUUSD") -> MarketQuote | None:
        stmt = (
            select(MarketQuote)
            .where(MarketQuote.symbol == symbol)
            .order_by(desc(MarketQuote.captured_at_utc))
            .limit(1)
        )
        return session.scalar(stmt)

    def get_reference_quote_before(
        self,
        session: Session,
        *,
        symbol: str,
        target_utc: datetime,
    ) -> MarketQuote | None:
        """Obtiene la cotización más cercana anterior o igual a target_utc."""
        stmt = (
            select(MarketQuote)
            .where(
                MarketQuote.symbol == symbol,
                MarketQuote.captured_at_utc <= target_utc,
            )
            .order_by(desc(MarketQuote.captured_at_utc))
            .limit(1)
        )
        ref = session.scalar(stmt)
        if ref is not None:
            return ref
        # Si aún no hay 24h de historia, usar la cotización más antigua registrada
        oldest_stmt = (
            select(MarketQuote)
            .where(MarketQuote.symbol == symbol)
            .order_by(MarketQuote.captured_at_utc.asc())
            .limit(1)
        )
        return session.scalar(oldest_stmt)

    def list_quotes(
        self,
        session: Session,
        *,
        symbol: str = "XAUUSD",
        limit: int = 100,
    ) -> list[MarketQuote]:
        stmt = (
            select(MarketQuote)
            .where(MarketQuote.symbol == symbol)
            .order_by(desc(MarketQuote.captured_at_utc))
            .limit(limit)
        )
        return list(session.scalars(stmt).all())

    def list_recent_fetches(
        self,
        session: Session,
        *,
        provider_id: UUID,
        limit: int = 10,
    ) -> list[MarketQuoteFetch]:
        stmt = (
            select(MarketQuoteFetch)
            .where(MarketQuoteFetch.provider_id == provider_id)
            .order_by(desc(MarketQuoteFetch.fetched_at_utc))
            .limit(limit)
        )
        return list(session.scalars(stmt).all())

    def count_external_fetches_in_month(
        self,
        session: Session,
        *,
        provider_id: UUID,
        now_utc: datetime,
    ) -> int:
        dt = now_utc.astimezone(UTC)
        stmt = select(func.count(MarketQuoteFetch.id)).where(
            MarketQuoteFetch.provider_id == provider_id,
            extract("year", MarketQuoteFetch.fetched_at_utc) == dt.year,
            extract("month", MarketQuoteFetch.fetched_at_utc) == dt.month,
            MarketQuoteFetch.status.in_(
                ("SUCCESS_NEW", "SUCCESS_UNCHANGED", "FAILED", "RATE_LIMITED")
            ),
        )
        return int(session.scalar(stmt) or 0)
