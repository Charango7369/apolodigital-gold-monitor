"""Worker independiente de ingesta global cada 15 minutos."""

import argparse
import logging
import signal
import sys
import time
from datetime import UTC, datetime, timedelta

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.services.alert_service import AlertService
from app.services.exchange_rate_service import ExchangeRateService
from app.services.quote_ingestion_service import QuoteIngestionService, normalize_bucket_utc

logger = logging.getLogger("goldmonitor.worker")


def seconds_until_next_bucket(now_utc: datetime, interval_minutes: int = 15) -> float:
    """Calcula segundos restantes hasta la próxima ventana exacta UTC."""
    current_bucket = normalize_bucket_utc(now_utc, interval_minutes)
    next_bucket = current_bucket + timedelta(minutes=interval_minutes)
    return max(1.0, (next_bucket - now_utc.astimezone(UTC)).total_seconds())


def run_cycle() -> None:
    """Ejecuta un ciclo de ingesta de oro y sincronización BCB tolerante a fallos."""
    quote_result = QuoteIngestionService().ingest_once()
    logger.info(
        "quote_ingestion_cycle status=%s provider=%s bucket=%s price=%s detail=%s",
        quote_result.status,
        quote_result.provider_code,
        quote_result.bucket_utc.isoformat(),
        quote_result.price_oz_usd,
        quote_result.detail,
    )
    try:
        bcb_rate = ExchangeRateService().sync_from_bcb()
        logger.info(
            "bcb_sync_cycle date=%s rate=%s method=%s",
            bcb_rate.effective_date.isoformat(),
            bcb_rate.official_rate,
            bcb_rate.ingestion_method,
        )
    except Exception as exc:
        logger.warning("bcb_sync_failed error=%s", exc)
    try:
        fired = AlertService().evaluate_all_tenants()
        logger.info("alert_evaluation_cycle events_created=%s", fired)
    except Exception as exc:
        logger.warning("alert_evaluation_failed error=%s", exc)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ApoloDigital Gold Monitor Worker")
    parser.add_argument("--once", action="store_true", help="Ejecuta un único ciclo y termina")
    args = parser.parse_args(argv)

    settings = get_settings()
    configure_logging(settings.log_level)

    if args.once:
        run_cycle()
        return 0

    if not settings.scheduler_enabled:
        logger.info("Scheduler deshabilitado (SCHEDULER_ENABLED=false). Saliendo.")
        return 0

    running = True

    def _stop_handler(_signum: int, _frame: object) -> None:
        nonlocal running
        running = False

    signal.signal(signal.SIGINT, _stop_handler)
    signal.signal(signal.SIGTERM, _stop_handler)

    logger.info("Worker iniciado con intervalo de %s minutos", settings.poll_interval_minutes)
    while running:
        run_cycle()
        if not running:
            break
        wait_seconds = seconds_until_next_bucket(
            datetime.now(UTC), settings.poll_interval_minutes
        )
        time.sleep(wait_seconds)

    logger.info("Worker detenido limpiamente.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
