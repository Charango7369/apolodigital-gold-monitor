"""Pruebas de migraciones Alembic (upgrade -> downgrade -> upgrade) en PostgreSQL real."""

from uuid import uuid4

import psycopg
from sqlalchemy import create_engine, inspect, text

from alembic import command
from alembic.config import Config
from tests.conftest import BACKEND_DIR, _get_admin_dsn


def test_alembic_upgrade_downgrade_cycle(pg_test_db: dict[str, str]) -> None:
    db_name = f"goldmonitor_mig_{uuid4().hex[:8]}"
    admin_dsn = _get_admin_dsn()
    host_db = admin_dsn.rsplit("/", 1)[0].split("@")[1]
    mig_url = f"postgresql+psycopg://goldmonitor_owner:dev_owner_password@{host_db}/{db_name}"

    with psycopg.connect(admin_dsn, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute(f'CREATE DATABASE "{db_name}" OWNER goldmonitor_owner;')

    cfg = Config(pg_test_db["alembic_cfg_path"])
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", mig_url)

    engine = create_engine(mig_url)
    try:
        command.upgrade(cfg, "head")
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
                "active_tenant_registry",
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

        # Reversión limpia hacia base y reaplicación hacia head
        command.downgrade(cfg, "base")
        with engine.connect() as conn:
            assert "tenants" not in set(inspect(conn).get_table_names())

        command.upgrade(cfg, "head")
        with engine.connect() as conn:
            assert "tenants" in set(inspect(conn).get_table_names())
    finally:
        engine.dispose()
        with psycopg.connect(admin_dsn, autocommit=True) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT pg_terminate_backend(pid)
                    FROM pg_stat_activity
                    WHERE datname = %s AND pid <> pg_backend_pid();
                    """,
                    (db_name,),
                )
                cur.execute(f'DROP DATABASE IF EXISTS "{db_name}";')
