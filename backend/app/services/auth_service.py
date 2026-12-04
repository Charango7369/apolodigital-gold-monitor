"""Servicio de autenticación, validación de membresías y emisión de JWT."""

from uuid import UUID

from app.core.exceptions import AuthenticationError, AuthorizationError
from app.db.session import open_global_session
from app.repositories.user_repository import MembershipRecord, UserRepository
from app.schemas.auth import (
    CurrentUserResponse,
    LoginRequest,
    TenantMembershipOut,
    TokenResponse,
)
from app.security.jwt import TokenPayload, create_access_token
from app.security.passwords import verify_password


def _to_membership_out(item: MembershipRecord) -> TenantMembershipOut:
    return TenantMembershipOut(
        tenant_id=item.tenant_id,
        tenant_slug=item.tenant_slug,
        commercial_name=item.commercial_name,
        city_focus=item.city_focus,
        role=item.role,
    )


class AuthService:
    """Orquesta login y cambio seguro de empresa activa."""

    def __init__(self, user_repo: UserRepository | None = None) -> None:
        self._user_repo = user_repo or UserRepository()

    def login(self, payload: LoginRequest) -> TokenResponse:
        with open_global_session() as session:
            user = self._user_repo.get_by_email(session, payload.email)
            if user is None or not user.is_active:
                raise AuthenticationError("Credenciales inválidas")
            if not verify_password(payload.password, user.password_hash):
                raise AuthenticationError("Credenciales inválidas")

            memberships = self._user_repo.list_active_memberships(session, user.id)
            active_tenant_id: UUID | None = None
            active_role: str | None = None

            if payload.tenant_id is not None:
                matched = next(
                    (m for m in memberships if m.tenant_id == payload.tenant_id),
                    None,
                )
                if matched is None:
                    raise AuthorizationError("No tiene acceso activo a la empresa solicitada")
                active_tenant_id = matched.tenant_id
                active_role = matched.role
            elif len(memberships) == 1:
                active_tenant_id = memberships[0].tenant_id
                active_role = memberships[0].role

            token = create_access_token(
                user_id=user.id,
                tenant_id=active_tenant_id,
                role=active_role,
                is_platform_admin=user.is_platform_admin,
            )
            return TokenResponse(
                access_token=token,
                active_tenant_id=active_tenant_id,
                active_role=active_role,
                memberships=[_to_membership_out(m) for m in memberships],
            )

    def switch_tenant(self, principal: TokenPayload, target_tenant_id: UUID) -> TokenResponse:
        with open_global_session() as session:
            user = self._user_repo.get_by_id(session, principal.user_id)
            if user is None or not user.is_active:
                raise AuthenticationError("Usuario inactivo o inexistente")

            memberships = self._user_repo.list_active_memberships(session, user.id)
            matched = next((m for m in memberships if m.tenant_id == target_tenant_id), None)
            if matched is None:
                raise AuthorizationError("No tiene acceso activo a la empresa solicitada")

            token = create_access_token(
                user_id=user.id,
                tenant_id=matched.tenant_id,
                role=matched.role,
                is_platform_admin=user.is_platform_admin,
            )
            return TokenResponse(
                access_token=token,
                active_tenant_id=matched.tenant_id,
                active_role=matched.role,
                memberships=[_to_membership_out(m) for m in memberships],
            )

    def get_me(self, principal: TokenPayload) -> CurrentUserResponse:
        with open_global_session() as session:
            user = self._user_repo.get_by_id(session, principal.user_id)
            if user is None or not user.is_active:
                raise AuthenticationError("Usuario inactivo o inexistente")
            memberships = self._user_repo.list_active_memberships(session, user.id)
            return CurrentUserResponse(
                user_id=user.id,
                email=user.email,
                full_name=user.full_name,
                is_platform_admin=user.is_platform_admin,
                active_tenant_id=principal.tenant_id,
                active_role=principal.role,
                memberships=[_to_membership_out(m) for m in memberships],
            )
