"""Router API v1 de planes SaaS, suscripciones, branding y administración global."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select

from app.core.constants import ADMIN_ROLES
from app.core.exceptions import NotFoundError
from app.db.session import open_global_session, open_tenant_session
from app.models.global_models import PlanCatalog, PlatformAuditLog
from app.models.tenant_models import (
    Tenant,
    TenantAlertRule,
    TenantSubscription,
    TenantUser,
)
from app.schemas.plans import (
    AdminSubscriptionUpdateRequest,
    AdminTenantSummaryOut,
    CurrentSubscriptionResponse,
    PlanCatalogOut,
    TenantBrandingUpdateRequest,
    TenantSubscriptionOut,
)
from app.schemas.platform import AdminResetPasswordRequest, AdminResetPasswordResponse
from app.schemas.tenants import TenantOut
from app.security.dependencies import (
    TenantContext,
    get_current_platform_admin,
    get_current_tenant,
    require_platform_admin,
    require_roles,
)
from app.security.jwt import TokenPayload
from app.services.platform_service import PlatformService

router = APIRouter(tags=["plans"])
_require_tenant_admin = require_roles(*ADMIN_ROLES)


@router.get("/plans", response_model=list[PlanCatalogOut])
def list_plans() -> list[PlanCatalogOut]:
    """Lista el catálogo público de planes SaaS disponibles."""
    with open_global_session() as session:
        rows = session.scalars(select(PlanCatalog)).all()
        order = {"FREE": 0, "BASIC": 1, "PRO": 2, "ENTERPRISE": 3}
        rows_sorted = sorted(rows, key=lambda p: order.get(p.code, 99))
        return [PlanCatalogOut.model_validate(p) for p in rows_sorted]


@router.get("/subscriptions/current", response_model=CurrentSubscriptionResponse)
def get_current_subscription(
    tenant: Annotated[TenantContext, Depends(get_current_tenant)],
) -> CurrentSubscriptionResponse:
    """Devuelve el plan activo, uso de cuotas e historial de suscripciones del tenant."""
    with open_tenant_session(tenant.id) as session:
        plan = session.get(PlanCatalog, tenant.plan_code)
        if plan is None:
            raise NotFoundError("Plan no encontrado")
        users_used = (
            session.scalar(
                select(func.count(TenantUser.id)).where(
                    TenantUser.tenant_id == tenant.id,
                    TenantUser.is_active.is_(True),
                )
            )
            or 0
        )
        alerts_used = (
            session.scalar(
                select(func.count(TenantAlertRule.id)).where(
                    TenantAlertRule.tenant_id == tenant.id
                )
            )
            or 0
        )
        subs = session.scalars(
            select(TenantSubscription)
            .where(TenantSubscription.tenant_id == tenant.id)
            .order_by(TenantSubscription.starts_at.desc())
        ).all()
        return CurrentSubscriptionResponse(
            tenant_id=tenant.id,
            plan=PlanCatalogOut.model_validate(plan),
            status=tenant.status,
            expires_at=tenant.expires_at,
            users_used=users_used,
            alerts_used=alerts_used,
            history=[TenantSubscriptionOut.model_validate(s) for s in subs],
        )


@router.patch("/tenants/current/branding", response_model=TenantOut)
def update_current_tenant_branding(
    payload: TenantBrandingUpdateRequest,
    principal: Annotated[TokenPayload, Depends(_require_tenant_admin)],
) -> TenantOut:
    """Actualiza el nombre comercial o logo del tenant activo (OWNER/ADMIN)."""
    assert principal.tenant_id is not None
    with open_tenant_session(principal.tenant_id) as session:
        tenant = session.get(Tenant, principal.tenant_id)
        if tenant is None:
            raise NotFoundError("Empresa no encontrada")
        if payload.commercial_name is not None:
            tenant.commercial_name = payload.commercial_name.strip()
        if "logo_url" in payload.model_fields_set:
            tenant.logo_url = payload.logo_url
        session.flush()
        return TenantOut.model_validate(tenant)


@router.get("/admin/tenants", response_model=list[AdminTenantSummaryOut])
def admin_list_tenants(
    _admin: Annotated[TokenPayload, Depends(require_platform_admin)],
) -> list[AdminTenantSummaryOut]:
    """Lista todas las empresas suscriptoras para el panel administrativo SaaS."""
    with open_global_session() as session:
        rows = session.scalars(select(Tenant).order_by(Tenant.created_at.desc())).all()
        return [AdminTenantSummaryOut.model_validate(t) for t in rows]


@router.patch(
    "/admin/tenants/{tenant_id}/subscription",
    response_model=AdminTenantSummaryOut,
)
def admin_update_tenant_subscription(
    tenant_id: str,
    payload: AdminSubscriptionUpdateRequest,
    admin: Annotated[TokenPayload, Depends(require_platform_admin)],
) -> AdminTenantSummaryOut:
    """Cambia el plan, estado o vencimiento de una empresa (solo platform admin)."""
    from uuid import UUID

    tid = UUID(tenant_id)
    with open_tenant_session(tid) as session:
        tenant = session.get(Tenant, tid)
        if tenant is None:
            raise NotFoundError("Empresa no encontrada")
        tenant.plan_code = payload.plan_code
        tenant.status = payload.status
        tenant.is_active = payload.status == "ACTIVE"
        tenant.expires_at = payload.expires_at
        session.add(
            TenantSubscription(
                tenant_id=tid,
                plan_code=payload.plan_code,
                status=payload.status,
                expires_at=payload.expires_at,
                created_by_user_id=admin.user_id,
            )
        )
        session.add(
            PlatformAuditLog(
                actor_user_id=admin.user_id,
                target_tenant_id=tid,
                action="SUBSCRIPTION_UPDATED",
                entity_type="tenants",
                entity_id=tid,
                details_json={"plan_code": payload.plan_code, "status": payload.status},
            )
        )
        session.flush()
        return AdminTenantSummaryOut.model_validate(tenant)


@router.post(
    "/admin/users/{user_id}/reset-password",
    response_model=AdminResetPasswordResponse,
)
def admin_reset_user_password(
    user_id: UUID,
    payload: AdminResetPasswordRequest,
    request: Request,
    admin: Annotated[TokenPayload, Depends(get_current_platform_admin)],
) -> AdminResetPasswordResponse:
    """Restablece la contraseña de cualquier usuario en cualquier tenant (solo SuperAdmin)."""
    return PlatformService().admin_reset_user_password(
        admin,
        user_id,
        payload,
        ip_raw=request.client.host if request.client else None,
    )
