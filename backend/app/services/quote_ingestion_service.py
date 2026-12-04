"""Servicio de ingesta global de cotizaciones XAU/USD cada 15 minutos."""

import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from app.core.config import Settings, get_settings
from app.db.session import open_global_session
from app.integrations.providers.base import (
    GoldQuoteProvider,
    ProviderError,
    ProviderRateLimitError,
    QuoteSnapshot,
)
from app.integrations.providers.factory import build_gold_quote_provider
from app.repositories.market_quote_repository import MarketQuoteRepository

_GOLD_INGESTION_LOCK_ID = 9042001


def normalize_bucket_utc(dt_utc: datetime, interval_minutes: int = 15) -> datetime:
    """Normaliza un datetime UTC al inicio exacto de su ventana de 15 minutos."""
    utc = dt_utc.astimezone(UTC)
    minute_bucket = (utc.minute // interval_minutes) * interval_minutes
    return utc.replace(minute=minute_bucket, second=0, microsecond=0)


@dataclass(frozen=True, slots=True)
class IngestionResult:
    """Resultado auditable de un ciclo de ingesta."""

    status: str
    bucket_utc: datetime
    provider_code: str
    quote_id: UUID | None = None
    price_oz_usd: Decimal | None = None
    detail: str | None = None


class QuoteIngestionService:
    """Orquesta bloqueo distribuido, idempotencia, circuit breaker y reintentos."""

    def __init__(
        self,
        *,
        provider: GoldQuoteProvider | None = None,
        repo: MarketQuoteRepository | None = None,
        settings: Settings | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self._settings = settings or get_settings()
        self._provider = provider or build_gold_quote_provider(self._settings)
        self._repo = repo or MarketQuoteRepository()
        self._sleep = sleep_fn

    def _is_circuit_open(self, fetches: list, now_utc: datetime) -> bool:
        threshold = self._settings.gold_circuit_breaker_threshold
        cooldown = self._settings.gold_circuit_breaker_cooldown_seconds
        if len(fetches) < threshold:
            return False
        recent = fetches[:threshold]
        if not all(f.status in ("FAILED", "RATE_LIMITED") for f in recent):
            return False
        latest_fail_at = recent[0].fetched_at_utc.astimezone(UTC)
        return (now_utc - latest_fail_at).total_seconds() <= cooldown

    def _fetch_with_retries(self) -> QuoteSnapshot:
        max_attempts = 3
        for attempt in range(max_attempts):
            try:
                return self._provider.fetch_spot_xau_usd()
            except ProviderRateLimitError:
                raise
            except ProviderError as exc:
                if not exc.retryable or attempt == max_attempts - 1:
                    raise
                self._sleep(float(2**attempt))
        raise ProviderError("Fallo inesperado en ciclo de reintentos")

    def ingest_once(self, *, now_utc: datetime | None = None) -> IngestionResult:
        """Ejecuta una captura global idempotente para la ventana UTC actual."""
        now = (now_utc or datetime.now(UTC)).astimezone(UTC)
        bucket = normalize_bucket_utc(now, self._settings.poll_interval_minutes)

        with open_global_session() as session:
            if not self._repo.try_advisory_xact_lock(session, _GOLD_INGESTION_LOCK_ID):
                return IngestionResult(
                    status="LOCKED_BY_OTHER",
                    bucket_utc=bucket,
                    provider_code=self._provider.provider_code,
                    detail="Otro worker mantiene el bloqueo distribuido",
                )

            provider_row = self._repo.get_provider_by_code(session, self._provider.provider_code)
            if provider_row is None or not provider_row.is_active:
                return IngestionResult(
                    status="PROVIDER_INACTIVE",
                    bucket_utc=bucket,
                    provider_code=self._provider.provider_code,
                    detail="Proveedor no registrado o inactivo",
                )

            if self._repo.has_successful_fetch_in_bucket(
                session, provider_id=provider_row.id, bucket_utc=bucket
            ):
                return IngestionResult(
                    status="ALREADY_INGESTED_BUCKET",
                    bucket_utc=bucket,
                    provider_code=provider_row.code,
                    detail="Ventana UTC de 15 minutos ya capturada",
                )

            quota_limit = (
                self._settings.goldapi_monthly_quota_limit or provider_row.monthly_quota_limit
            )
            if quota_limit is not None:
                used = self._repo.count_external_fetches_in_month(
                    session, provider_id=provider_row.id, now_utc=now
                )
                if used >= quota_limit:
                    self._repo.record_non_success_fetch(
                        session,
                        provider_id=provider_row.id,
                        bucket_utc=bucket,
                        status="QUOTA_BLOCKED",
                        http_status=None,
                        error_message=f"Cuota mensual alcanzada ({used}/{quota_limit})",
                        fetched_at_utc=now,
                    )
                    return IngestionResult(
                        status="QUOTA_BLOCKED",
                        bucket_utc=bucket,
                        provider_code=provider_row.code,
                        detail=f"Cuota mensual alcanzada ({used}/{quota_limit})",
                    )

            recent_fetches = self._repo.list_recent_fetches(
                session,
                provider_id=provider_row.id,
                limit=self._settings.gold_circuit_breaker_threshold,
            )
            if self._is_circuit_open(recent_fetches, now):
                self._repo.record_non_success_fetch(
                    session,
                    provider_id=provider_row.id,
                    bucket_utc=bucket,
                    status="CIRCUIT_OPEN",
                    http_status=None,
                    error_message="Circuit breaker abierto por fallos consecutivos",
                    fetched_at_utc=now,
                )
                return IngestionResult(
                    status="CIRCUIT_OPEN",
                    bucket_utc=bucket,
                    provider_code=provider_row.code,
                    detail="Circuit breaker abierto",
                )

            try:
                snapshot = self._fetch_with_retries()
            except ProviderRateLimitError as exc:
                self._repo.record_non_success_fetch(
                    session,
                    provider_id=provider_row.id,
                    bucket_utc=bucket,
                    status="RATE_LIMITED",
                    http_status=exc.http_status,
                    error_message=exc.message,
                    fetched_at_utc=now,
                )
                return IngestionResult(
                    status="RATE_LIMITED",
                    bucket_utc=bucket,
                    provider_code=provider_row.code,
                    detail=exc.message,
                )
            except ProviderError as exc:
                self._repo.record_non_success_fetch(
                    session,
                    provider_id=provider_row.id,
                    bucket_utc=bucket,
                    status="FAILED",
                    http_status=exc.http_status,
                    error_message=exc.message,
                    fetched_at_utc=now,
                )
                return IngestionResult(
                    status="FAILED",
                    bucket_utc=bucket,
                    provider_code=provider_row.code,
                    detail=exc.message,
                )

            latest = self._repo.get_latest_quote(session, symbol=snapshot.symbol)
            unchanged = (
                latest is not None
                and latest.price_oz_usd == snapshot.price_oz_usd
                and latest.bid_oz_usd == snapshot.bid_oz_usd
                and latest.ask_oz_usd == snapshot.ask_oz_usd
            )
            fetch_status = "SUCCESS_UNCHANGED" if unchanged else "SUCCESS_NEW"

            fetch_id = self._repo.insert_success_fetch_idempotent(
                session,
                provider_id=provider_row.id,
                bucket_utc=bucket,
                status=fetch_status,
                http_status=snapshot.http_status,
                latency_ms=snapshot.latency_ms,
                raw_payload=snapshot.raw_payload,
                fetched_at_utc=now,
            )
            if fetch_id is None:
                return IngestionResult(
                    status="ALREADY_INGESTED_BUCKET",
                    bucket_utc=bucket,
                    provider_code=provider_row.code,
                )

            ref_quote = self._repo.get_reference_quote_before(
                session,
                symbol=snapshot.symbol,
                target_utc=now - timedelta(hours=24),
            )
            change_abs: Decimal | None = None
            change_pct: Decimal | None = None
            if ref_quote is not None and ref_quote.price_oz_usd > 0:
                change_abs = (snapshot.price_oz_usd - ref_quote.price_oz_usd).quantize(
                    Decimal("0.000001"), rounding=ROUND_HALF_UP
                )
                change_pct = (
                    (change_abs / ref_quote.price_oz_usd) * Decimal("100")
                ).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)

            quote_row = self._repo.insert_market_quote(
                session,
                provider_id=provider_row.id,
                fetch_id=fetch_id,
                symbol=snapshot.symbol,
                currency=snapshot.currency,
                price_oz_usd=snapshot.price_oz_usd,
                bid_oz_usd=snapshot.bid_oz_usd,
                ask_oz_usd=snapshot.ask_oz_usd,
                high_oz_usd=snapshot.high_oz_usd,
                low_oz_usd=snapshot.low_oz_usd,
                change_abs_usd=change_abs,
                change_pct=change_pct,
                change_source="COMPUTED_INTERNAL",
                provider_http_date_utc=snapshot.provider_timestamp_utc,
                captured_at_utc=now,
            )
            return IngestionResult(
                status=fetch_status,
                bucket_utc=bucket,
                provider_code=provider_row.code,
                quote_id=quote_row.id,
                price_oz_usd=quote_row.price_oz_usd,
            )
