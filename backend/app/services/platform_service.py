"""Servicios transaccionales del módulo SuperAdmin de plataforma (/platform/*)."""

import logging
import secrets
import string
from datetime import UTC, datetime
from ipaddress import ip_address
from uuid import UUID, uuid4

from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError

from app.core.exceptions import AppError, ConflictError, NotFoundError
from app.db.session import open_platform_session
from app.models.global_models import LoginAttempt, PlatformAuditLog, RefreshToken, User
from app.models.tenant_models import (
    Tenant,
    TenantAlertRule,
    TenantAuditLog,
    TenantPricingSetting,
    TenantSubscription,
    TenantUser,
)
from app.repositories.user_repository import UserRepository
from app.schemas.platform import (
    AdminResetPasswordRequest,
    AdminResetPasswordResponse,
    PlatformAuditLogOut,
    PlatformMetricsOut,
    PlatformTenantCreateRequest,
    PlatformTenantCreateResponse,
    PlatformTenantSummaryOut,
    PlatformTenantUpdateRequest,
    PlatformUserMembershipOut,
    PlatformUserOut,
)
from app.security.jwt import TokenPayload
from app.security.passwords import hash_password


def _normalize_ip(raw_ip: str | None) -> str | None:
    if not raw_ip:
        return None
    try:
        return str(ip_address(raw_ip))
    except ValueError:
        return None


_logger = logging.getLogger(__name__)


def _generate_compliant_password(length: int = 14) -> str:
    upper = string.ascii_uppercase
    lower = string.ascii_lowercase
    digits = string.digits
    special = "!@#$%^&*_-+="
    all_chars = upper + lower + digits + special
    chars = [
        secrets.choice(upper),
        secrets.choice(lower),
        secrets.choice(digits),
        secrets.choice(special),
        *[secrets.choice(all_chars) for _ in range(max(length - 4, 4))],
    ]
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


class PlatformService:
    """Orquesta administración global de empresas, suscripciones, usuarios y auditoría."""

    def __init__(self, user_repo: UserRepository | None = None) -> None:
        self._user_repo = user_repo or UserRepository()

    def _to_tenant_summary(self, session, tenant: Tenant) -> PlatformTenantSummaryOut:
        users_count = (
            session.scalar(
                select(func.count(TenantUser.id)).where(
                    TenantUser.tenant_id == tenant.id,
                    TenantUser.is_active.is_(True),
                )
            )
            or 0
        )
        alerts_count = (
            session.scalar(
                select(func.count(TenantAlertRule.id)).where(
                    TenantAlertRule.tenant_id == tenant.id
                )
            )
            or 0
        )
        return PlatformTenantSummaryOut(
            id=tenant.id,
            slug=tenant.slug,
            legal_name=tenant.legal_name,
            commercial_name=tenant.commercial_name,
            city_focus=tenant.city_focus,
            status=tenant.status,
            plan_code=tenant.plan_code,
            logo_url=tenant.logo_url,
            expires_at=tenant.expires_at,
            deleted_at=tenant.deleted_at,
            is_active=tenant.is_active,
            created_at=tenant.created_at,
            users_count=users_count,
            alerts_count=alerts_count,
        )

    def get_metrics(self) -> PlatformMetricsOut:
        with open_platform_session() as session:
            tenants = session.scalars(select(Tenant)).all()
            total_users = session.scalar(select(func.count(User.id))) or 0
            plan_dist: dict[str, int] = {"FREE": 0, "BASIC": 0, "PRO": 0, "ENTERPRISE": 0}
            active = 0
            suspended = 0
            deleted = 0
            for t in tenants:
                if t.deleted_at is not None or t.status.upper() == "DELETED":
                    deleted += 1
                elif t.status.upper() == "SUSPENDED" or not t.is_active:
                    suspended += 1
                else:
                    active += 1
                plan_dist[t.plan_code] = plan_dist.get(t.plan_code, 0) + 1

            logs = session.scalars(
                select(PlatformAuditLog).order_by(PlatformAuditLog.created_at_utc.desc()).limit(10)
            ).all()
            return PlatformMetricsOut(
                total_tenants=len(tenants),
                active_tenants=active,
                suspended_tenants=suspended,
                deleted_tenants=deleted,
                total_users=total_users,
                plan_distribution=plan_dist,
                recent_audit_logs=[
                    PlatformAuditLogOut(
                        id=entry.id,
                        actor_user_id=entry.actor_user_id,
                        target_tenant_id=entry.target_tenant_id,
                        action=entry.action,
                        entity_type=entry.entity_type,
                        entity_id=entry.entity_id,
                        details_json=entry.details_json,
                        ip_address=str(entry.ip_address) if entry.ip_address else None,
                        created_at_utc=entry.created_at_utc,
                    )
                    for entry in logs
                ],
            )

    def list_tenants(
        self,
        *,
        search: str | None = None,
        status_filter: str | None = None,
        plan_code: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[PlatformTenantSummaryOut]:
        with open_platform_session() as session:
            stmt = select(Tenant).order_by(Tenant.created_at.desc())
            if status_filter:
                stmt = stmt.where(Tenant.status == status_filter.upper())
            if plan_code:
                stmt = stmt.where(Tenant.plan_code == plan_code.upper())
            if search:
                q = f"%{search.strip().lower()}%"
                stmt = stmt.where(
                    func.lower(Tenant.commercial_name).like(q)
                    | func.lower(Tenant.slug).like(q)
                )
            rows = session.scalars(stmt.offset(offset).limit(limit)).all()
            return [self._to_tenant_summary(session, t) for t in rows]

    def get_tenant(self, tenant_id: UUID) -> PlatformTenantSummaryOut:
        with open_platform_session() as session:
            tenant = session.get(Tenant, tenant_id)
            if tenant is None:
                raise NotFoundError("Empresa no encontrada")
            return self._to_tenant_summary(session, tenant)

    def create_tenant_atomic(
        self,
        actor: TokenPayload,
        payload: PlatformTenantCreateRequest,
        *,
        ip_raw: str | None = None,
        user_agent: str | None = None,
    ) -> PlatformTenantCreateResponse:
        new_tenant_id = uuid4()
        temp_password: str | None = None
        raw_password = payload.owner_password
        if not raw_password:
            temp_password = secrets.token_urlsafe(14)
            raw_password = temp_password

        try:
            with open_platform_session() as session:
                tenant = Tenant(
                    id=new_tenant_id,
                    slug=payload.slug.strip().lower(),
                    legal_name=payload.legal_name.strip(),
                    commercial_name=payload.commercial_name.strip(),
                    city_focus=payload.city_focus,
                    plan_code=payload.plan_code,
                    status="ACTIVE",
                    is_active=True,
                )
                session.add(tenant)
                session.flush()

                session.add(
                    TenantSubscription(
                        tenant_id=tenant.id,
                        plan_code=payload.plan_code,
                        status="ACTIVE",
                        created_by_user_id=actor.user_id,
                    )
                )
                session.add(
                    TenantPricingSetting(
                        tenant_id=tenant.id,
                        default_exchange_rate_mode="OFFICIAL_BCB",
                        updated_by_user_id=actor.user_id,
                    )
                )

                owner = self._user_repo.get_by_email(session, payload.owner_email)
                if owner is None:
                    owner = User(
                        email=payload.owner_email.strip().lower(),
                        password_hash=hash_password(raw_password),
                        full_name=payload.owner_full_name.strip(),
                        is_active=True,
                        is_platform_admin=False,
                        must_change_password=True,
                    )
                    session.add(owner)
                    session.flush()

                session.add(
                    TenantUser(
                        tenant_id=tenant.id,
                        user_id=owner.id,
                        role="OWNER",
                        is_active=True,
                    )
                )
                session.add(
                    PlatformAuditLog(
                        actor_user_id=actor.user_id,
                        target_tenant_id=tenant.id,
                        action="TENANT_CREATED",
                        entity_type="tenants",
                        entity_id=tenant.id,
                        details_json={
                            "slug": tenant.slug,
                            "plan_code": tenant.plan_code,
                            "owner_email": owner.email,
                            "user_agent": user_agent,
                        },
                        ip_address=_normalize_ip(ip_raw),
                    )
                )
                session.flush()
                summary = self._to_tenant_summary(session, tenant)
                return PlatformTenantCreateResponse(
                    tenant=summary,
                    owner_user_id=owner.id,
                    owner_email=owner.email,
                    temporary_password=temp_password,
                    must_change_password=owner.must_change_password,
                )
        except IntegrityError as exc:
            raise ConflictError("Ya existe una empresa con ese slug") from exc

    def update_tenant(
        self,
        actor: TokenPayload,
        tenant_id: UUID,
        payload: PlatformTenantUpdateRequest,
        *,
        ip_raw: str | None = None,
    ) -> PlatformTenantSummaryOut:
        with open_platform_session() as session:
            tenant = session.get(Tenant, tenant_id)
            if tenant is None:
                raise NotFoundError("Empresa no encontrada")

            before = {"plan_code": tenant.plan_code, "commercial_name": tenant.commercial_name}
            if payload.commercial_name is not None:
                tenant.commercial_name = payload.commercial_name.strip()
            if payload.legal_name is not None:
                tenant.legal_name = payload.legal_name.strip()
            if payload.city_focus is not None:
                tenant.city_focus = payload.city_focus
            if "expires_at" in payload.model_fields_set:
                tenant.expires_at = payload.expires_at

            action = "TENANT_UPDATED"
            if payload.plan_code is not None and payload.plan_code != tenant.plan_code:
                tenant.plan_code = payload.plan_code
                action = "PLAN_CHANGED"
                session.add(
                    TenantSubscription(
                        tenant_id=tenant.id,
                        plan_code=payload.plan_code,
                        status=tenant.status,
                        expires_at=tenant.expires_at,
                        created_by_user_id=actor.user_id,
                    )
                )

            session.add(
                PlatformAuditLog(
                    actor_user_id=actor.user_id,
                    target_tenant_id=tenant.id,
                    action=action,
                    entity_type="tenants",
                    entity_id=tenant.id,
                    details_json={"before": before, "after_plan": tenant.plan_code},
                    ip_address=_normalize_ip(ip_raw),
                )
            )
            session.flush()
            return self._to_tenant_summary(session, tenant)

    def suspend_tenant(
        self,
        actor: TokenPayload,
        tenant_id: UUID,
        reason: str,
        *,
        ip_raw: str | None = None,
    ) -> PlatformTenantSummaryOut:
        if actor.tenant_id == tenant_id:
            raise AppError("No puede suspender su propia empresa activa", code="self_tenant_guard")
        with open_platform_session() as session:
            tenant = session.get(Tenant, tenant_id)
            if tenant is None or tenant.deleted_at is not None:
                raise NotFoundError("Empresa no encontrada")
            tenant.status = "SUSPENDED"
            tenant.is_active = False
            session.add(
                PlatformAuditLog(
                    actor_user_id=actor.user_id,
                    target_tenant_id=tenant.id,
                    action="TENANT_SUSPENDED",
                    entity_type="tenants",
                    entity_id=tenant.id,
                    details_json={"reason": reason},
                    ip_address=_normalize_ip(ip_raw),
                )
            )
            session.flush()
            return self._to_tenant_summary(session, tenant)

    def reactivate_tenant(
        self,
        actor: TokenPayload,
        tenant_id: UUID,
        reason: str,
        *,
        ip_raw: str | None = None,
    ) -> PlatformTenantSummaryOut:
        with open_platform_session() as session:
            tenant = session.get(Tenant, tenant_id)
            if tenant is None or tenant.deleted_at is not None:
                raise NotFoundError("Empresa no encontrada")
            tenant.status = "ACTIVE"
            tenant.is_active = True
            session.add(
                PlatformAuditLog(
                    actor_user_id=actor.user_id,
                    target_tenant_id=tenant.id,
                    action="TENANT_REACTIVATED",
                    entity_type="tenants",
                    entity_id=tenant.id,
                    details_json={"reason": reason},
                    ip_address=_normalize_ip(ip_raw),
                )
            )
            session.flush()
            return self._to_tenant_summary(session, tenant)

    def soft_delete_tenant(
        self,
        actor: TokenPayload,
        tenant_id: UUID,
        *,
        ip_raw: str | None = None,
    ) -> PlatformTenantSummaryOut:
        if actor.tenant_id == tenant_id:
            raise AppError("No puede eliminar su propia empresa activa", code="self_tenant_guard")
        with open_platform_session() as session:
            tenant = session.get(Tenant, tenant_id)
            if tenant is None:
                raise NotFoundError("Empresa no encontrada")
            tenant.status = "DELETED"
            tenant.is_active = False
            tenant.deleted_at = datetime.now(UTC)
            session.add(
                PlatformAuditLog(
                    actor_user_id=actor.user_id,
                    target_tenant_id=tenant.id,
                    action="TENANT_SOFT_DELETED",
                    entity_type="tenants",
                    entity_id=tenant.id,
                    details_json={"slug": tenant.slug},
                    ip_address=_normalize_ip(ip_raw),
                )
            )
            session.flush()
            return self._to_tenant_summary(session, tenant)

    def list_users(
        self,
        *,
        tenant_id: UUID | None = None,
        role: str | None = None,
        is_active: bool | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[PlatformUserOut]:
        with open_platform_session() as session:
            stmt = select(User).order_by(User.created_at.desc())
            if is_active is not None:
                stmt = stmt.where(User.is_active.is_(is_active))
            users = session.scalars(stmt.offset(offset).limit(limit)).all()

            all_memberships = session.execute(
                select(TenantUser, Tenant).join(Tenant, TenantUser.tenant_id == Tenant.id)
            ).all()
            by_user: dict[UUID, list[PlatformUserMembershipOut]] = {}
            for tu, t in all_memberships:
                by_user.setdefault(tu.user_id, []).append(
                    PlatformUserMembershipOut(
                        tenant_id=t.id,
                        tenant_slug=t.slug,
                        commercial_name=t.commercial_name,
                        role=tu.role,
                        is_active=tu.is_active,
                    )
                )

            result: list[PlatformUserOut] = []
            for u in users:
                ms = by_user.get(u.id, [])
                if tenant_id is not None and not any(m.tenant_id == tenant_id for m in ms):
                    continue
                if role is not None and not any(m.role == role.upper() for m in ms):
                    continue
                result.append(
                    PlatformUserOut(
                        id=u.id,
                        email=u.email,
                        full_name=u.full_name,
                        is_active=u.is_active,
                        is_platform_admin=u.is_platform_admin,
                        must_change_password=u.must_change_password,
                        created_at=u.created_at,
                        memberships=ms,
                    )
                )
            return result

    def list_audit_logs(
        self,
        *,
        action: str | None = None,
        target_tenant_id: UUID | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[PlatformAuditLogOut]:
        with open_platform_session() as session:
            stmt = select(PlatformAuditLog).order_by(PlatformAuditLog.created_at_utc.desc())
            if action:
                stmt = stmt.where(PlatformAuditLog.action == action.upper())
            if target_tenant_id is not None:
                stmt = stmt.where(PlatformAuditLog.target_tenant_id == target_tenant_id)
            rows = session.scalars(stmt.offset(offset).limit(limit)).all()
            return [
                PlatformAuditLogOut(
                    id=entry.id,
                    actor_user_id=entry.actor_user_id,
                    target_tenant_id=entry.target_tenant_id,
                    action=entry.action,
                    entity_type=entry.entity_type,
                    entity_id=entry.entity_id,
                    details_json=entry.details_json,
                    ip_address=str(entry.ip_address) if entry.ip_address else None,
                    created_at_utc=entry.created_at_utc,
                )
                for entry in rows
            ]

    def admin_reset_user_password(
        self,
        admin: TokenPayload,
        target_user_id: UUID,
        payload: AdminResetPasswordRequest,
        *,
        ip_raw: str | None = None,
    ) -> AdminResetPasswordResponse:
        now = datetime.now(UTC)
        generated_temp: str | None = None
        raw_password = payload.new_password
        if raw_password is None:
            generated_temp = _generate_compliant_password()
            raw_password = generated_temp

        normalized_ip = _normalize_ip(ip_raw)

        with open_platform_session() as session:
            user = session.get(User, target_user_id)
            if user is None:
                raise NotFoundError("Usuario no encontrado")

            affected_tenant_id = payload.tenant_id
            if affected_tenant_id is None:
                affected_tenant_id = session.scalar(
                    select(TenantUser.tenant_id)
                    .where(
                        TenantUser.user_id == user.id,
                        TenantUser.is_active.is_(True),
                    )
                    .limit(1)
                )

            user.password_hash = hash_password(raw_password)
            user.must_change_password = True
            user.token_valid_after = now
            user.token_version += 1

            session.execute(
                update(RefreshToken)
                .where(
                    RefreshToken.user_id == user.id,
                    RefreshToken.revoked_at.is_(None),
                )
                .values(revoked_at=now)
            )
            session.execute(
                delete(LoginAttempt).where(
                    LoginAttempt.email == user.email.lower(),
                    LoginAttempt.success.is_(False),
                )
            )

            audit_details = {
                "usuario_afectado": str(user.id),
                "email_afectado": user.email,
                "tenant_afectado": str(affected_tenant_id) if affected_tenant_id else None,
                "superadmin_responsable": str(admin.user_id),
                "mode": "manual" if payload.new_password is not None else "generated",
            }
            session.add(
                PlatformAuditLog(
                    actor_user_id=admin.user_id,
                    target_tenant_id=affected_tenant_id,
                    action="PASSWORD_RESET",
                    entity_type="users",
                    entity_id=user.id,
                    details_json=audit_details,
                    ip_address=normalized_ip,
                )
            )
            if affected_tenant_id is not None:
                session.add(
                    TenantAuditLog(
                        tenant_id=affected_tenant_id,
                        actor_user_id=admin.user_id,
                        action="PASSWORD_RESET",
                        entity_type="users",
                        entity_id=user.id,
                        after_state=audit_details,
                        ip_address=normalized_ip,
                    )
                )

            _logger.info(
                "PASSWORD_RESET executed by superadmin=%s target_user=%s tenant=%s",
                admin.user_id,
                user.id,
                affected_tenant_id,
            )

            return AdminResetPasswordResponse(
                success=True,
                message="Contraseña restablecida correctamente",
                temporary_password=generated_temp,
            )
