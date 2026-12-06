"""Repositorio de acceso a datos para entidades de empresa (bajo RLS)."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.global_models import User
from app.models.tenant_models import Tenant, TenantPricingSetting, TenantUser


class TenantRepository:
    """Operaciones ORM sobre tenants y miembros acotados por RLS."""

    def get_current_tenant(self, session: Session, tenant_id: UUID) -> Tenant | None:
        return session.get(Tenant, tenant_id)

    def get_pricing_settings(
        self, session: Session, tenant_id: UUID
    ) -> TenantPricingSetting | None:
        stmt = select(TenantPricingSetting).where(TenantPricingSetting.tenant_id == tenant_id)
        return session.scalar(stmt)

    def create_tenant(
        self,
        session: Session,
        *,
        tenant_id: UUID,
        slug: str,
        legal_name: str,
        commercial_name: str,
        city_focus: str,
        plan_code: str = "PRO",
    ) -> Tenant:
        tenant = Tenant(
            id=tenant_id,
            slug=slug.strip().lower(),
            legal_name=legal_name.strip(),
            commercial_name=commercial_name.strip(),
            city_focus=city_focus,
            plan_code=plan_code,
            status="ACTIVE",
            is_active=True,
        )
        session.add(tenant)
        session.flush()
        return tenant

    def create_default_pricing_settings(
        self,
        session: Session,
        *,
        tenant_id: UUID,
        updated_by_user_id: UUID,
    ) -> TenantPricingSetting:
        settings = TenantPricingSetting(
            tenant_id=tenant_id,
            default_exchange_rate_mode="OFFICIAL_BCB",
            updated_by_user_id=updated_by_user_id,
        )
        session.add(settings)
        session.flush()
        return settings

    def add_member(
        self,
        session: Session,
        *,
        tenant_id: UUID,
        user_id: UUID,
        role: str,
    ) -> TenantUser:
        membership = TenantUser(
            tenant_id=tenant_id,
            user_id=user_id,
            role=role,
            is_active=True,
        )
        session.add(membership)
        session.flush()
        return membership

    def get_member_by_user(
        self,
        session: Session,
        *,
        tenant_id: UUID,
        user_id: UUID,
    ) -> TenantUser | None:
        stmt = select(TenantUser).where(
            TenantUser.tenant_id == tenant_id,
            TenantUser.user_id == user_id,
        )
        return session.scalar(stmt)

    def list_members_with_users(
        self, session: Session, *, tenant_id: UUID
    ) -> list[tuple[TenantUser, User]]:
        stmt = (
            select(TenantUser, User)
            .join(User, User.id == TenantUser.user_id)
            .where(TenantUser.tenant_id == tenant_id)
            .order_by(TenantUser.created_at.asc())
        )
        return list(session.execute(stmt).tuples().all())
