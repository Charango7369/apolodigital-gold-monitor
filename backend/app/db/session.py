"""Gestión de engine, sesiones y contexto transaccional RLS por tenant."""

from collections.abc import Generator
from contextlib import contextmanager
from uuid import UUID

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


def _reset_tenant_context_on_return(dbapi_connection: object, _connection_record: object) -> None:
    """Limpia explícitamente la variable de sesión RLS al devolver la conexión al pool."""
    if dbapi_connection is None or getattr(dbapi_connection, "closed", False):
        return
    prev_autocommit = getattr(dbapi_connection, "autocommit", False)
    try:
        if not prev_autocommit:
            dbapi_connection.rollback()  # type: ignore[attr-defined]
            dbapi_connection.autocommit = True  # type: ignore[attr-defined]
        cursor = dbapi_connection.cursor()  # type: ignore[attr-defined]
        try:
            cursor.execute("RESET app.current_tenant_id")
            cursor.execute("RESET app.current_user_id")
            cursor.execute("RESET app.is_platform_admin")
        finally:
            cursor.close()
    finally:
        if not prev_autocommit and not getattr(dbapi_connection, "closed", False):
            dbapi_connection.autocommit = prev_autocommit  # type: ignore[attr-defined]


def build_engine(database_url: str | None = None, **engine_kwargs: object) -> Engine:
    """Construye un Engine SQLAlchemy con limpieza defensiva en el pool."""
    url = database_url or get_settings().database_url
    engine = create_engine(
        url,
        pool_pre_ping=True,
        **engine_kwargs,
    )
    event.listen(engine, "checkin", _reset_tenant_context_on_return)
    return engine


_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def get_engine() -> Engine:
    """Retorna el singleton de Engine de la aplicación."""
    global _engine
    if _engine is None:
        _engine = build_engine()
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    """Retorna la fábrica de sesiones ligada al Engine actual."""
    global _session_factory
    if _session_factory is None:
        _session_factory = sessionmaker(
            bind=get_engine(),
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
        )
    return _session_factory


def reset_engine_cache() -> None:
    """Reinicia el cache de engine/sessionmaker (útil en pruebas)."""
    global _engine, _session_factory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _session_factory = None


def set_tenant_rls_context(session: Session, tenant_id: UUID) -> None:
    """Aplica el tenant_id únicamente a la transacción en curso (is_local=true)."""
    session.execute(
        text("SELECT set_config('app.current_tenant_id', :tenant_id, true)"),
        {"tenant_id": str(tenant_id)},
    )


@contextmanager
def open_global_session() -> Generator[Session, None, None]:
    """Abre una sesión transaccional sin contexto de tenant (solo tablas globales/auth)."""
    session = get_session_factory()()
    try:
        with session.begin():
            yield session
    finally:
        session.close()


@contextmanager
def open_platform_session() -> Generator[Session, None, None]:
    """Abre una sesión transaccional con bandera local app.is_platform_admin=true."""
    session = get_session_factory()()
    try:
        with session.begin():
            session.execute(text("SELECT set_config('app.is_platform_admin', 'true', true)"))
            yield session
    finally:
        session.close()


@contextmanager
def open_tenant_session(tenant_id: UUID) -> Generator[Session, None, None]:
    """Abre una sesión transaccional acotada a un tenant vía PostgreSQL RLS."""
    session = get_session_factory()()
    try:
        with session.begin():
            set_tenant_rls_context(session, tenant_id)
            yield session
    finally:
        session.close()
