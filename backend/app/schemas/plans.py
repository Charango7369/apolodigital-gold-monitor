"""Esquemas Pydantic para planes SaaS, suscripciones, branding y administración."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class PlanCatalogOut(BaseModel):
    """Definición pública de un plan SaaS."""

    model_config = ConfigDict(from_attributes=True)

    code: str
    name: str
    max_users: int | None
    max_alerts: int | None
    history_days: int | None
    excel_export_enabled: bool
    api_access_enabled: bool
    whatsapp_enabled: bool
    advanced_api_enabled: bool
    custom_integrations_enabled: bool
    priority_support: bool


class TenantSubscriptionOut(BaseModel):
    """Registro de suscripción del tenant."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    plan_code: str
    status: str
    starts_at: datetime
    expires_at: datetime | None
    created_at: datetime


class CurrentSubscriptionResponse(BaseModel):
    """Estado de suscripción, plan activo y uso actual del tenant."""

    tenant_id: UUID
    plan: PlanCatalogOut
    status: str
    expires_at: datetime | None
    users_used: int
    alerts_used: int
    history: list[TenantSubscriptionOut]


class TenantBrandingUpdateRequest(BaseModel):
    """Actualización de branding básico del tenant (OWNER/ADMIN)."""

    commercial_name: str | None = Field(default=None, min_length=2, max_length=200)
    logo_url: str | None = Field(default=None, max_length=500)


class AdminTenantSummaryOut(BaseModel):
    """Resumen de tenant para el panel administrativo global (is_platform_admin)."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    slug: str
    legal_name: str
    commercial_name: str
    city_focus: str
    status: str
    plan_code: str
    logo_url: str | None
    expires_at: datetime | None
    is_active: bool
    created_at: datetime


class AdminSubscriptionUpdateRequest(BaseModel):
    """Cambio de plan o estado de suscripción por superadministrador."""

    plan_code: Literal["FREE", "BASIC", "PRO", "ENTERPRISE"]
    status: Literal["ACTIVE", "SUSPENDED", "PAST_DUE"] = "ACTIVE"
    expires_at: datetime | None = None
