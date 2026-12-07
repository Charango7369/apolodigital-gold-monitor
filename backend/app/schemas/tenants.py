"""Esquemas Pydantic para administración multiempresa, usuarios y auditoría."""

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class TenantCreateRequest(BaseModel):
    """Creación de una nueva empresa suscriptora y su propietario inicial."""

    slug: str = Field(min_length=2, max_length=80, pattern=r"^[a-z0-9-]+$")
    legal_name: str = Field(min_length=2, max_length=200)
    commercial_name: str = Field(min_length=2, max_length=200)
    city_focus: Literal["La Paz", "Apolo", "Mapiri", "Guanay", "Teoponte", "Otro"] = "La Paz"
    owner_email: EmailStr
    owner_full_name: str = Field(min_length=2, max_length=160)
    owner_password: str = Field(min_length=10, max_length=128)
    plan_code: Literal["FREE", "BASIC", "PRO", "ENTERPRISE"] = "PRO"


class TenantOut(BaseModel):
    """Representación pública de empresa."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    slug: str
    legal_name: str
    commercial_name: str
    city_focus: str
    status: str = "ACTIVE"
    plan_code: str = "PRO"
    logo_url: str | None = None
    expires_at: datetime | None = None
    is_active: bool
    created_at: datetime


class TenantPricingSettingsOut(BaseModel):
    """Configuración comercial por empresa."""

    model_config = ConfigDict(from_attributes=True)

    default_exchange_rate_mode: str
    default_margin_buy_pct: Decimal
    default_margin_sell_pct: Decimal
    display_decimals_bob: int


class TenantCurrentDetailResponse(BaseModel):
    """Detalle de la empresa activa autenticada."""

    tenant: TenantOut
    pricing_settings: TenantPricingSettingsOut | None


class TenantUserCreateRequest(BaseModel):
    """Alta o vinculación de usuario dentro de la empresa activa."""

    email: EmailStr
    full_name: str = Field(min_length=2, max_length=160)
    password: str | None = Field(default=None, min_length=10, max_length=128)
    role: Literal["OWNER", "ADMIN", "ANALYST", "VIEWER"]


class TenantUserOut(BaseModel):
    """Miembro de la empresa activa."""

    membership_id: UUID
    user_id: UUID
    email: EmailStr
    full_name: str
    role: str
    is_active: bool
    created_at: datetime


class AuditLogOut(BaseModel):
    """Registro de auditoría de la empresa activa."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    actor_user_id: UUID | None
    action: str
    entity_type: str
    entity_id: UUID | None
    before_state: dict | None
    after_state: dict | None
    ip_address: str | None
    created_at_utc: datetime
