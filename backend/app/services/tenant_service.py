"""Servicios de administración multiempresa, usuarios de tenant y auditoría."""

from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError

from app.core.exceptions import AppError, ConflictError, NotFoundError
from app.db.session import open_tenant_session
from app.models.global_models import PlatformAuditLog
from app.models.tenant_models import TenantSubscription
from app.repositories.audit_repository import AuditRepository
from app.repositories.tenant_repository import TenantRepository
from app.repositories.user_repository import UserRepository
from app.schemas.tenants import (
    AuditLogOut,
    TenantCreateRequest,
    TenantCurrentDetailResponse,
    TenantOut,
    TenantPricingSettingsOut,
    TenantUserCreateRequest,
    TenantUserOut,
)
from app.security.jwt import TokenPayload
from app.security.passwords import hash_password
from app.services.plan_guard import enforce_user_limit


class TenantService:
    """Lógica de negocio de empresas y miembros con aislamiento RLS."""

    def __init__(
        self,
        tenant_repo: TenantRepository | None = None,
        user_repo: UserRepository | None = None,
        audit_repo: AuditRepository | None = None,
    ) -> None:
        self._tenant_repo = tenant_repo or TenantRepository()
        self._user_repo = user_repo or UserRepository()
        self._audit_repo = audit_repo or AuditRepository()

    def create_tenant(
        self,
        actor: TokenPayload,
        payload: TenantCreateRequest,
        *,
        ip_address: str | None = None,
    ) -> TenantOut:
        new_tenant_id = uuid4()
        try:
            with open_tenant_session(new_tenant_id) as session:
                tenant = self._tenant_repo.create_tenant(
                    session,
                    tenant_id=new_tenant_id,
                    slug=payload.slug,
                    legal_name=payload.legal_name,
                    commercial_name=payload.commercial_name,
                    city_focus=payload.city_focus,
                    plan_code=payload.plan_code,
                )
                session.add(
                    TenantSubscription(
                        tenant_id=tenant.id,
                        plan_code=payload.plan_code,
                        status="ACTIVE",
                        created_by_user_id=actor.user_id,
                    )
                )

                owner = self._user_repo.get_by_email(session, payload.owner_email)
                if owner is None:
                    owner = self._user_repo.create_user(
                        session,
                        email=payload.owner_email,
                        password_hash=hash_password(payload.owner_password),
                        full_name=payload.owner_full_name,
                    )

                self._tenant_repo.add_member(
                    session,
                    tenant_id=tenant.id,
                    user_id=owner.id,
                    role="OWNER",
                )
                self._tenant_repo.create_default_pricing_settings(
                    session,
                    tenant_id=tenant.id,
                    updated_by_user_id=actor.user_id,
                )
                self._audit_repo.record(
                    session,
                    tenant_id=tenant.id,
                    actor_user_id=actor.user_id,
                    action="TENANT_CREATED",
                    entity_type="tenants",
                    entity_id=tenant.id,
                    after_state={
                        "slug": tenant.slug,
                        "commercial_name": tenant.commercial_name,
                        "owner_email": owner.email,
                        "plan_code": tenant.plan_code,
                    },
                    ip_address=ip_address,
                )
                session.add(
                    PlatformAuditLog(
                        actor_user_id=actor.user_id,
                        target_tenant_id=tenant.id,
                        action="TENANT_CREATED",
                        entity_type="tenants",
                        entity_id=tenant.id,
                        details_json={"slug": tenant.slug, "plan_code": tenant.plan_code},
                        ip_address=ip_address,
                    )
                )
                return TenantOut.model_validate(tenant)
        except IntegrityError as exc:
            raise ConflictError("Ya existe una empresa con ese slug") from exc

    def get_current_tenant_detail(self, tenant_id: UUID) -> TenantCurrentDetailResponse:
        with open_tenant_session(tenant_id) as session:
            tenant = self._tenant_repo.get_current_tenant(session, tenant_id)
            if tenant is None:
                raise NotFoundError("Empresa no encontrada")
            settings = self._tenant_repo.get_pricing_settings(session, tenant_id)
            return TenantCurrentDetailResponse(
                tenant=TenantOut.model_validate(tenant),
                pricing_settings=(
                    TenantPricingSettingsOut.model_validate(settings) if settings else None
                ),
            )

    def list_tenant_users(self, tenant_id: UUID) -> list[TenantUserOut]:
        with open_tenant_session(tenant_id) as session:
            rows = self._tenant_repo.list_members_with_users(session, tenant_id=tenant_id)
            return [
                TenantUserOut(
                    membership_id=membership.id,
                    user_id=user.id,
                    email=user.email,
                    full_name=user.full_name,
                    role=membership.role,
                    is_active=membership.is_active,
                    created_at=membership.created_at,
                )
                for membership, user in rows
            ]

    def add_tenant_user(
        self,
        actor: TokenPayload,
        payload: TenantUserCreateRequest,
        *,
        ip_address: str | None = None,
    ) -> TenantUserOut:
        assert actor.tenant_id is not None
        tenant_id = actor.tenant_id

        with open_tenant_session(tenant_id) as session:
            enforce_user_limit(session, tenant_id)
            user = self._user_repo.get_by_email(session, payload.email)
            if user is None:
                if not payload.password:
                    raise AppError(
                        "Debe proporcionar una contraseña inicial para nuevos usuarios",
                        code="password_required",
                    )
                user = self._user_repo.create_user(
                    session,
                    email=payload.email,
                    password_hash=hash_password(payload.password),
                    full_name=payload.full_name,
                )

            existing = self._tenant_repo.get_member_by_user(
                session, tenant_id=tenant_id, user_id=user.id
            )
            if existing is not None:
                raise ConflictError("El usuario ya pertenece a esta empresa")

            membership = self._tenant_repo.add_member(
                session,
                tenant_id=tenant_id,
                user_id=user.id,
                role=payload.role,
            )
            self._audit_repo.record(
                session,
                tenant_id=tenant_id,
                actor_user_id=actor.user_id,
                action="TENANT_USER_ADDED",
                entity_type="tenant_users",
                entity_id=membership.id,
                after_state={"email": user.email, "role": membership.role},
                ip_address=ip_address,
            )
            return TenantUserOut(
                membership_id=membership.id,
                user_id=user.id,
                email=user.email,
                full_name=user.full_name,
                role=membership.role,
                is_active=membership.is_active,
                created_at=membership.created_at,
            )

    def list_audit_logs(self, tenant_id: UUID, *, limit: int = 50) -> list[AuditLogOut]:
        with open_tenant_session(tenant_id) as session:
            entries = self._audit_repo.list_recent(session, tenant_id=tenant_id, limit=limit)
            return [
                AuditLogOut(
                    id=entry.id,
                    actor_user_id=entry.actor_user_id,
                    action=entry.action,
                    entity_type=entry.entity_type,
                    entity_id=entry.entity_id,
                    before_state=entry.before_state,
                    after_state=entry.after_state,
                    ip_address=str(entry.ip_address) if entry.ip_address else None,
                    created_at_utc=entry.created_at_utc,
                )
                for entry in entries
            ]
