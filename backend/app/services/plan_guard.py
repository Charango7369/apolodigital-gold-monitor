"""Validación de límites y funciones según el plan de suscripción del tenant."""

from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import PlanLimitError
from app.models.global_models import PlanCatalog
from app.models.tenant_models import Tenant, TenantAlertRule, TenantUser

PlanFeature = Literal[
    "excel_export",
    "api_access",
    "whatsapp",
    "advanced_api",
    "custom_integrations",
    "priority_support",
]


def get_tenant_plan(session: Session, tenant_id: UUID) -> PlanCatalog | None:
    """Obtiene el plan vigente del tenant dentro de la sesión actual."""
    tenant = session.get(Tenant, tenant_id)
    if tenant is None:
        return None
    return session.get(PlanCatalog, tenant.plan_code)


def enforce_user_limit(session: Session, tenant_id: UUID) -> None:
    """Impide superar el límite de usuarios activos permitidos por el plan."""
    plan = get_tenant_plan(session, tenant_id)
    if plan is None or plan.max_users is None:
        return
    active_users = session.scalar(
        select(func.count(TenantUser.id)).where(
            TenantUser.tenant_id == tenant_id,
            TenantUser.is_active.is_(True),
        )
    )
    if (active_users or 0) >= plan.max_users:
        raise PlanLimitError(
            f"El {plan.name} permite máximo {plan.max_users} usuario(s). Actualice su plan."
        )


def enforce_alert_limit(session: Session, tenant_id: UUID) -> None:
    """Impide superar el límite de reglas de alerta permitidas por el plan."""
    plan = get_tenant_plan(session, tenant_id)
    if plan is None or plan.max_alerts is None:
        return
    alert_count = session.scalar(
        select(func.count(TenantAlertRule.id)).where(TenantAlertRule.tenant_id == tenant_id)
    )
    if (alert_count or 0) >= plan.max_alerts:
        raise PlanLimitError(
            f"El {plan.name} permite máximo {plan.max_alerts} alerta(s). Actualice su plan."
        )


def get_history_cutoff(session: Session, tenant_id: UUID) -> datetime | None:
    """Calcula la fecha mínima de historial permitida por el plan del tenant."""
    plan = get_tenant_plan(session, tenant_id)
    if plan is None or plan.history_days is None:
        return None
    return datetime.now(UTC) - timedelta(days=plan.history_days)


def check_plan_feature(session: Session, tenant_id: UUID, feature: PlanFeature) -> None:
    """Valida si una función avanzada está habilitada en el plan del tenant."""
    plan = get_tenant_plan(session, tenant_id)
    if plan is None:
        raise PlanLimitError("Plan de suscripción no encontrado")
    enabled_map: dict[PlanFeature, bool] = {
        "excel_export": plan.excel_export_enabled,
        "api_access": plan.api_access_enabled,
        "whatsapp": plan.whatsapp_enabled,
        "advanced_api": plan.advanced_api_enabled,
        "custom_integrations": plan.custom_integrations_enabled,
        "priority_support": plan.priority_support,
    }
    if not enabled_map[feature]:
        raise PlanLimitError(
            f"La función '{feature}' no está incluida en el {plan.name}."
        )
