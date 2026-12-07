"""Esquemas Pydantic v2 para el panel SuperAdmin de plataforma (/platform/*)."""

import re
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

PlanLiteral = Literal["FREE", "BASIC", "PRO", "ENTERPRISE"]
CityFocusLiteral = Literal["La Paz", "Apolo", "Mapiri", "Guanay", "Teoponte", "Otro"]


class PlatformTenantCreateRequest(BaseModel):
    """Alta atómica de nueva empresa y su OWNER inicial."""

    slug: str = Field(min_length=2, max_length=80, pattern=r"^[a-z0-9-]+$")
    legal_name: str = Field(min_length=2, max_length=200)
    commercial_name: str = Field(min_length=2, max_length=200)
    city_focus: CityFocusLiteral = "La Paz"
    plan_code: PlanLiteral = "PRO"
    owner_full_name: str = Field(min_length=2, max_length=160)
    owner_email: EmailStr
    owner_password: str | None = Field(default=None, min_length=10, max_length=128)


class PlatformTenantSummaryOut(BaseModel):
    """Resumen de tenant en el panel global."""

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
    deleted_at: datetime | None
    is_active: bool
    created_at: datetime
    users_count: int = 0
    alerts_count: int = 0


class PlatformTenantCreateResponse(BaseModel):
    """Respuesta de alta atómica incluyendo credenciales temporales del OWNER."""

    tenant: PlatformTenantSummaryOut
    owner_user_id: UUID
    owner_email: EmailStr
    temporary_password: str | None = None
    must_change_password: bool = True


class PlatformTenantUpdateRequest(BaseModel):
    """Actualización de datos básicos y/o cambio de plan."""

    commercial_name: str | None = Field(default=None, min_length=2, max_length=200)
    legal_name: str | None = Field(default=None, min_length=2, max_length=200)
    city_focus: CityFocusLiteral | None = None
    plan_code: PlanLiteral | None = None
    expires_at: datetime | None = None


class PlatformReasonRequest(BaseModel):
    """Motivo obligatorio para suspender o reactivar una empresa."""

    reason: str = Field(min_length=5, max_length=300)


class PlatformUserMembershipOut(BaseModel):
    """Membresía resumida de un usuario en la vista global."""

    tenant_id: UUID
    tenant_slug: str
    commercial_name: str
    role: str
    is_active: bool


class PlatformUserOut(BaseModel):
    """Usuario global visible desde /platform/users."""

    id: UUID
    email: EmailStr
    full_name: str
    is_active: bool
    is_platform_admin: bool
    must_change_password: bool
    created_at: datetime
    memberships: list[PlatformUserMembershipOut]


class PlatformAuditLogOut(BaseModel):
    """Evento inmutable de auditoría global de plataforma."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    actor_user_id: UUID | None
    target_tenant_id: UUID | None
    action: str
    entity_type: str
    entity_id: UUID | None
    details_json: dict | None
    ip_address: str | None
    created_at_utc: datetime


class PlatformMetricsOut(BaseModel):
    """KPIs globales de la plataforma SaaS."""

    total_tenants: int
    active_tenants: int
    suspended_tenants: int
    deleted_tenants: int
    total_users: int
    plan_distribution: dict[str, int]
    recent_audit_logs: list[PlatformAuditLogOut]


class AdminResetPasswordRequest(BaseModel):
    """Solicitud de restablecimiento de contraseña por SuperAdmin."""

    new_password: str | None = Field(default=None, min_length=8, max_length=128)
    tenant_id: UUID | None = None

    @field_validator("new_password")
    @classmethod
    def validate_password_complexity(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if len(value) < 8:
            raise ValueError("La contraseña debe tener al menos 8 caracteres")
        if not re.search(r"[A-Z]", value):
            raise ValueError("La contraseña debe incluir al menos una letra mayúscula")
        if not re.search(r"[a-z]", value):
            raise ValueError("La contraseña debe incluir al menos una letra minúscula")
        if not re.search(r"\d", value):
            raise ValueError("La contraseña debe incluir al menos un número")
        if not re.search(r"[^A-Za-z0-9]", value):
            raise ValueError("La contraseña debe incluir al menos un carácter especial")
        return value


class AdminResetPasswordResponse(BaseModel):
    """Respuesta estándar de restablecimiento de contraseña."""

    success: bool = True
    message: str = "Contraseña restablecida correctamente"
    temporary_password: str | None = None
