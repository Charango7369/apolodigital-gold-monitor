"""Repositorio inmutable (append-only) de bitácora de auditoría por empresa."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.tenant_models import TenantAuditLog


class AuditRepository:
    """Registro y lectura de eventos de auditoría bajo RLS."""

    def record(
        self,
        session: Session,
        *,
        tenant_id: UUID,
        actor_user_id: UUID | None,
        action: str,
        entity_type: str,
        entity_id: UUID | None = None,
        before_state: dict | None = None,
        after_state: dict | None = None,
        ip_address: str | None = None,
    ) -> TenantAuditLog:
        entry = TenantAuditLog(
            tenant_id=tenant_id,
            actor_user_id=actor_user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            before_state=before_state,
            after_state=after_state,
            ip_address=ip_address,
        )
        session.add(entry)
        session.flush()
        return entry

    def list_recent(
        self,
        session: Session,
        *,
        tenant_id: UUID,
        limit: int = 50,
    ) -> list[TenantAuditLog]:
        stmt = (
            select(TenantAuditLog)
            .where(TenantAuditLog.tenant_id == tenant_id)
            .order_by(TenantAuditLog.created_at_utc.desc())
            .limit(limit)
        )
        return list(session.scalars(stmt).all())
