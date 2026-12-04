"""Servicio de sincronización y gestión del Tipo de Cambio Oficial (BCB y Manual)."""

from datetime import UTC, date, datetime
from decimal import Decimal

from app.core.config import Settings, get_settings
from app.core.exceptions import NotFoundError
from app.db.session import open_global_session
from app.integrations.providers.base import OfficialExchangeRateProvider
from app.integrations.providers.factory import build_bcb_provider
from app.models.global_models import OfficialExchangeRate
from app.repositories.exchange_rate_repository import ExchangeRateRepository


class ExchangeRateService:
    """Gestiona la obtención oficial desde BCB y el respaldo manual administrado."""

    def __init__(
        self,
        *,
        provider: OfficialExchangeRateProvider | None = None,
        repo: ExchangeRateRepository | None = None,
        settings: Settings | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._provider = provider or build_bcb_provider(self._settings)
        self._repo = repo or ExchangeRateRepository()

    def sync_from_bcb(self, *, now_utc: datetime | None = None) -> OfficialExchangeRate:
        snapshot = self._provider.fetch_latest_usd_bob()
        now = (now_utc or datetime.now(UTC)).astimezone(UTC)
        with open_global_session() as session:
            return self._repo.upsert_official_rate(
                session,
                effective_date=snapshot.effective_date,
                official_rate=snapshot.official_rate,
                buy_rate=snapshot.buy_rate,
                sell_rate=snapshot.sell_rate,
                table_number=snapshot.table_number,
                ingestion_method="BCB_AUTO",
                captured_at_utc=now,
                source_code=snapshot.source_code,
                currency_pair=snapshot.currency_pair,
            )

    def set_manual_override(
        self,
        *,
        effective_date: date,
        official_rate: Decimal,
        table_number: str | None = None,
        now_utc: datetime | None = None,
    ) -> OfficialExchangeRate:
        now = (now_utc or datetime.now(UTC)).astimezone(UTC)
        with open_global_session() as session:
            return self._repo.upsert_official_rate(
                session,
                effective_date=effective_date,
                official_rate=official_rate,
                buy_rate=None,
                sell_rate=None,
                table_number=table_number,
                ingestion_method="MANUAL_OVERRIDE",
                captured_at_utc=now,
                source_code="BCB",
                currency_pair="USD_BOB",
            )

    def get_latest_official_rate(self) -> OfficialExchangeRate:
        with open_global_session() as session:
            rate = self._repo.get_latest_official_rate(session)
            if rate is None:
                raise NotFoundError("No existe tipo de cambio oficial registrado")
            return rate
