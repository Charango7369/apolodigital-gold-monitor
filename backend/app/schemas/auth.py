"""Esquemas Pydantic de autenticación y membresías multi-empresa."""

from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    """Credenciales de ingreso."""

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    tenant_id: UUID | None = None


class TenantMembershipOut(BaseModel):
    """Membresía activa de un usuario en una empresa."""

    tenant_id: UUID
    tenant_slug: str
    commercial_name: str
    city_focus: str
    role: str


class TokenResponse(BaseModel):
    """Respuesta de emisión de token de sesión."""

    access_token: str
    token_type: str = "bearer"
    active_tenant_id: UUID | None
    active_role: str | None
    memberships: list[TenantMembershipOut]


class SwitchTenantRequest(BaseModel):
    """Solicitud explícita de cambio de empresa activa."""

    tenant_id: UUID


class CurrentUserResponse(BaseModel):
    """Perfil autenticado y contexto de empresa actual."""

    user_id: UUID
    email: EmailStr
    full_name: str
    is_platform_admin: bool
    active_tenant_id: UUID | None
    active_role: str | None
    memberships: list[TenantMembershipOut]
