"""Dependencias FastAPI de autenticación, resolución de tenant y control RBAC."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.exceptions import AuthenticationError, AuthorizationError
from app.db.session import open_global_session, open_tenant_session
from app.models.tenant_models import Tenant
from app.repositories.user_repository import UserRepository
from app.security.jwt import TokenPayload, decode_access_token
from app.services.plan_guard import PlanFeature, check_plan_feature

_bearer_scheme = HTTPBearer(auto_error=False)


def get_current_principal(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)],
) -> TokenPayload:
    """Valida JWT y verifica que el usuario y su membresía activa sigan vigentes."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthenticationError("Autenticación Bearer requerida")

    payload = decode_access_token(credentials.credentials)
    repo = UserRepository()

    with open_global_session() as session:
        user = repo.get_by_id(session, payload.user_id)
        if user is None or not user.is_active:
            raise AuthenticationError("Usuario inactivo o inexistente")
        if payload.token_version != user.token_version:
            raise AuthenticationError("Sesión invalidada. Inicie sesión nuevamente.")

        if payload.tenant_id is not None:
            memberships = repo.list_active_memberships(session, user.id)
            matched = next((m for m in memberships if m.tenant_id == payload.tenant_id), None)
            if matched is None:
                raise AuthorizationError("Membresía de empresa revocada o inexistente")
            return TokenPayload(
                user_id=user.id,
                tenant_id=matched.tenant_id,
                role=matched.role,
                is_platform_admin=user.is_platform_admin,
                jti=payload.jti,
                token_type=payload.token_type,
                token_version=user.token_version,
            )

        return TokenPayload(
            user_id=user.id,
            tenant_id=None,
            role=None,
            is_platform_admin=user.is_platform_admin,
            jti=payload.jti,
            token_type=payload.token_type,
            token_version=user.token_version,
        )


def require_tenant_context(
    principal: Annotated[TokenPayload, Depends(get_current_principal)],
) -> TokenPayload:
    """Exige que el token tenga una empresa activa resuelta en el backend."""
    if principal.tenant_id is None or principal.role is None:
        raise AuthorizationError("Debe seleccionar una empresa activa para operar")
    return principal


def require_roles(*allowed_roles: str) -> Callable[[TokenPayload], TokenPayload]:
    """Factoría de dependencia RBAC para validar rol dentro de la empresa activa."""

    def _checker(
        principal: Annotated[TokenPayload, Depends(require_tenant_context)],
    ) -> TokenPayload:
        if principal.role not in allowed_roles:
            raise AuthorizationError("Su rol actual no tiene permisos para esta operación")
        return principal

    return _checker


def require_platform_admin(
    principal: Annotated[TokenPayload, Depends(get_current_principal)],
) -> TokenPayload:
    """Exige privilegio administrativo global de la plataforma."""
    if not principal.is_platform_admin:
        raise AuthorizationError("Platform admin required")
    return principal


def get_current_platform_admin(
    principal: Annotated[TokenPayload, Depends(get_current_principal)],
) -> TokenPayload:
    """Alias explícito para rutas /platform/* que valida is_platform_admin y usuario activo."""
    if not principal.is_platform_admin:
        raise AuthorizationError("Platform admin required")
    return principal


@dataclass(frozen=True, slots=True)
class TenantContext:
    """Contexto resuelto del tenant activo para el usuario autenticado."""

    id: UUID
    slug: str
    commercial_name: str
    city_focus: str
    status: str
    plan_code: str
    logo_url: str | None
    expires_at: datetime | None
    role: str


def get_current_tenant(
    principal: Annotated[TokenPayload, Depends(require_tenant_context)],
) -> TenantContext:
    """Resuelve automáticamente el tenant activo del usuario autenticado y valida vigencia."""
    assert principal.tenant_id is not None and principal.role is not None
    with open_tenant_session(principal.tenant_id) as session:
        tenant = session.get(Tenant, principal.tenant_id)
        if tenant is None or tenant.deleted_at is not None:
            raise AuthorizationError("Tenant suspended")
        if (not tenant.is_active or tenant.status.upper() != "ACTIVE") and (
            not principal.is_platform_admin
        ):
            raise AuthorizationError("Tenant suspended")
        if (
            tenant.expires_at is not None
            and tenant.expires_at < datetime.now(UTC)
            and not principal.is_platform_admin
        ):
            raise AuthorizationError("La suscripción de la empresa ha expirado")
        return TenantContext(
            id=tenant.id,
            slug=tenant.slug,
            commercial_name=tenant.commercial_name,
            city_focus=tenant.city_focus,
            status=tenant.status,
            plan_code=tenant.plan_code,
            logo_url=tenant.logo_url,
            expires_at=tenant.expires_at,
            role=principal.role,
        )


def require_plan_feature(feature: PlanFeature) -> Callable[[TenantContext], TenantContext]:
    """Dependencia FastAPI que valida que el plan del tenant habilite la función solicitada."""

    def _checker(
        tenant: Annotated[TenantContext, Depends(get_current_tenant)],
    ) -> TenantContext:
        with open_tenant_session(tenant.id) as session:
            check_plan_feature(session, tenant.id, feature)
        return tenant

    return _checker
