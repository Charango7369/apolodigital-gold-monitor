"""Dependencias FastAPI de autenticación, resolución de tenant y control RBAC."""

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.exceptions import AuthenticationError, AuthorizationError
from app.db.session import open_global_session
from app.repositories.user_repository import UserRepository
from app.security.jwt import TokenPayload, decode_access_token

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
            )

        return TokenPayload(
            user_id=user.id,
            tenant_id=None,
            role=None,
            is_platform_admin=user.is_platform_admin,
            jti=payload.jti,
            token_type=payload.token_type,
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
        raise AuthorizationError("Se requieren privilegios de administrador de plataforma")
    return principal
