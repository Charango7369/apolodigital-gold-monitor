"""Configuración compartida y fixtures de PostgreSQL real para pruebas."""

import os
from collections.abc import Generator
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient

from alembic import command
from alembic.config import Config
from app.core.config import get_settings
from app.db.session import reset_engine_cache
from app.main import create_app

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _get_admin_dsn() -> str:
    return os.environ.get(
        "TEST_PG_ADMIN_DSN",
        "postgresql://postgres:postgres_dev_password@localhost:55432/postgres",
    )


def _pg_available() -> bool:
    try:
        with psycopg.connect(_get_admin_dsn(), connect_timeout=2):
            return True
    except Exception:
        return False


@pytest.fixture(scope="session")
def pg_test_db() -> Generator[dict[str, str], None, None]:
    """Crea una base PostgreSQL aislada con roles owner y app (NOSUPERUSER NOBYPASSRLS)."""
    if not _pg_available():
        pytest.fail(
            "PostgreSQL no está accesible en localhost:55432. "
            "Inicie Docker Desktop y ejecute `docker compose up -d postgres`."
        )

    db_name = f"goldmonitor_test_{uuid4().hex[:10]}"
    owner_role = "goldmonitor_owner"
    app_role = "goldmonitor_app"
    owner_pwd = "dev_owner_password"
    app_pwd = "dev_app_password"

    with psycopg.connect(_get_admin_dsn(), autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                DO $$
                BEGIN
                    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{owner_role}') THEN
                        CREATE ROLE {owner_role} LOGIN PASSWORD '{owner_pwd}'
                            NOSUPERUSER NOCREATEDB NOCREATEROLE;
                    END IF;
                    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{app_role}') THEN
                        CREATE ROLE {app_role} LOGIN PASSWORD '{app_pwd}'
                            NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
                    END IF;
                END
                $$;
                """
            )
            cur.execute(f'CREATE DATABASE "{db_name}" OWNER {owner_role};')

    admin_base = _get_admin_dsn().rsplit("/", 1)[0]
    host_db = admin_base.split("@")[1]
    migration_url = f"postgresql+psycopg://{owner_role}:{owner_pwd}@{host_db}/{db_name}"
    app_url = f"postgresql+psycopg://{app_role}:{app_pwd}@{host_db}/{db_name}"

    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", migration_url)
    command.upgrade(cfg, "head")

    os.environ["DATABASE_URL"] = app_url
    os.environ["DATABASE_MIGRATION_URL"] = migration_url
    os.environ["JWT_SECRET_KEY"] = "TEST_ONLY_JWT_SECRET_MIN_32_BYTES_LONG_123456"
    get_settings.cache_clear()
    reset_engine_cache()

    try:
        yield {
            "db_name": db_name,
            "migration_url": migration_url,
            "app_url": app_url,
            "alembic_cfg_path": str(BACKEND_DIR / "alembic.ini"),
        }
    finally:
        reset_engine_cache()
        get_settings.cache_clear()
        with psycopg.connect(_get_admin_dsn(), autocommit=True) as conn:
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


@pytest.fixture()
def api_client(pg_test_db: dict[str, str]) -> Generator[TestClient, None, None]:
    """Cliente HTTP FastAPI conectado a la base PostgreSQL de prueba con rol app."""
    app = create_app()
    with TestClient(app) as client:
        yield client
