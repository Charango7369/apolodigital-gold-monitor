"""Pruebas de migraciones Alembic (upgrade -> downgrade -> upgrade) en PostgreSQL real."""

from sqlalchemy import create_engine, inspect, text

from alembic import command
from alembic.config import Config


def test_alembic_upgrade_downgrade_cycle(pg_test_db: dict[str, str]) -> None:
    cfg = Config(pg_test_db["alembic_cfg_path"])
    script_dir = str(pg_test_db["alembic_cfg_path"]).replace("alembic.ini", "alembic")
    cfg.set_main_option("script_location", script_dir)
    cfg.set_main_option("sqlalchemy.url", pg_test_db["migration_url"])

    engine = create_engine(pg_test_db["migration_url"])
    try:
        # Verificar tablas y seeds tras upgrade inicial
        with engine.connect() as conn:
            insp = inspect(conn)
            tables = set(insp.get_table_names())
            assert {
                "providers",
                "market_quote_fetches",
                "market_quotes",
                "official_exchange_rates",
                "purity_catalog",
                "users",
                "tenants",
                "tenant_users",
                "tenant_exchange_rates",
                "tenant_pricing_settings",
                "tenant_alert_rules",
                "tenant_alert_events",
                "tenant_simulations",
                "tenant_audit_logs",
            }.issubset(tables)

            karats = conn.execute(
                text("SELECT karat_code FROM purity_catalog ORDER BY sort_order")
            ).scalars().all()
            assert karats == ["24K", "22K", "18K", "14K", "10K"]

            providers = conn.execute(
                text("SELECT code FROM providers ORDER BY code")
            ).scalars().all()
            assert "goldapi_com" in providers
            assert "bcb" in providers

        # Probar reversión limpia
        command.downgrade(cfg, "base")
        with engine.connect() as conn:
            insp = inspect(conn)
            assert "tenants" not in set(insp.get_table_names())

        # Reaplicar hacia head
        command.upgrade(cfg, "head")
        with engine.connect() as conn:
            insp = inspect(conn)
            assert "tenants" in set(insp.get_table_names())
    finally:
        engine.dispose()
