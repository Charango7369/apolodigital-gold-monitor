"""Servicio de autenticación, refresh tokens, bloqueo por intentos y cambio de empresa."""

from datetime import UTC, datetime, timedelta
from ipaddress import ip_address
from uuid import UUID

from sqlalchemy import func, select

from app.core.exceptions import AuthenticationError, AuthorizationError, RateLimitError
from app.db.session import open_global_session
from app.models.global_models import LoginAttempt, PlatformAuditLog, RefreshToken
from app.repositories.user_repository import MembershipRecord, UserRepository
from app.schemas.auth import (
    CurrentUserResponse,
    LoginRequest,
    TenantMembershipOut,
    TokenResponse,
)
from app.security.jwt import (
    TokenPayload,
    create_access_token,
    generate_refresh_token,
    hash_refresh_token,
)
from app.security.passwords import verify_password

_MAX_FAILED_ATTEMPTS = 5
_LOCKOUT_WINDOW_MINUTES = 15
_REFRESH_TTL_DAYS = 30


def _normalize_ip(raw_ip: str | None) -> str | None:
    if not raw_ip:
        return None
    try:
        return str(ip_address(raw_ip))
    except ValueError:
        return None


def _to_membership_out(item: MembershipRecord) -> TenantMembershipOut:
    return TenantMembershipOut(
        tenant_id=item.tenant_id,
        tenant_slug=item.tenant_slug,
        commercial_name=item.commercial_name,
        city_focus=item.city_focus,
        role=item.role,
    )


class AuthService:
    """Orquesta login, refresh tokens rotatorios, rate-limit en BD y cambio de empresa."""

    def __init__(self, user_repo: UserRepository | None = None) -> None:
        self._user_repo = user_repo or UserRepository()

    def _record_login_attempt(
        self,
        session,
        *,
        email: str,
        ip: str | None,
        success: bool,
        failure_reason: str | None = None,
    ) -> None:
        session.add(
            LoginAttempt(
                email=email.strip().lower(),
                ip_address=_normalize_ip(ip),
                success=success,
                failure_reason=failure_reason,
            )
        )

    def _issue_refresh_token(
        self,
        session,
        *,
        user_id: UUID,
        tenant_id: UUID | None,
    ) -> str:
        raw_token, token_hash = generate_refresh_token()
        session.add(
            RefreshToken(
                user_id=user_id,
                tenant_id=tenant_id,
                token_hash=token_hash,
                expires_at=datetime.now(UTC) + timedelta(days=_REFRESH_TTL_DAYS),
            )
        )
        return raw_token

    def login(self, payload: LoginRequest, *, ip_address_raw: str | None = None) -> TokenResponse:
        normalized_email = payload.email.strip().lower()
        normalized_ip = _normalize_ip(ip_address_raw)
        cutoff = datetime.now(UTC) - timedelta(minutes=_LOCKOUT_WINDOW_MINUTES)

        with open_global_session() as session:
            user = self._user_repo.get_by_email(session, normalized_email)
            effective_cutoff = (
                max(cutoff, user.token_valid_after)
                if (user is not None and user.token_valid_after is not None)
                else cutoff
            )
            failed_count = session.scalar(
                select(func.count(LoginAttempt.id)).where(
                    LoginAttempt.email == normalized_email,
                    LoginAttempt.success.is_(False),
                    LoginAttempt.attempted_at_utc >= effective_cutoff,
                )
            )
            if (failed_count or 0) >= _MAX_FAILED_ATTEMPTS:
                session.add(
                    PlatformAuditLog(
                        action="LOGIN_LOCKED_OUT",
                        entity_type="auth",
                        details_json={"email": normalized_email},
                        ip_address=normalized_ip,
                    )
                )
                session.commit()
                raise RateLimitError(
                    "Cuenta bloqueada temporalmente por demasiados intentos fallidos."
                )

            if user is None or not user.is_active:
                self._record_login_attempt(
                    session,
                    email=normalized_email,
                    ip=normalized_ip,
                    success=False,
                    failure_reason="user_not_found_or_inactive",
                )
                session.commit()
                raise AuthenticationError("Credenciales inválidas")

            if not verify_password(payload.password, user.password_hash):
                self._record_login_attempt(
                    session,
                    email=normalized_email,
                    ip=normalized_ip,
                    success=False,
                    failure_reason="invalid_password",
                )
                session.commit()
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

            self._record_login_attempt(
                session,
                email=normalized_email,
                ip=normalized_ip,
                success=True,
            )
            access_token = create_access_token(
                user_id=user.id,
                tenant_id=active_tenant_id,
                role=active_role,
                is_platform_admin=user.is_platform_admin,
                token_version=user.token_version,
            )
            refresh_token = self._issue_refresh_token(
                session,
                user_id=user.id,
                tenant_id=active_tenant_id,
            )
            session.commit()

            return TokenResponse(
                access_token=access_token,
                refresh_token=refresh_token,
                active_tenant_id=active_tenant_id,
                active_role=active_role,
                memberships=[_to_membership_out(m) for m in memberships],
            )

    def refresh(
        self, raw_refresh_token: str, *, ip_address_raw: str | None = None
    ) -> TokenResponse:
        token_hash = hash_refresh_token(raw_refresh_token)
        now = datetime.now(UTC)

        with open_global_session() as session:
            row = session.scalar(
                select(RefreshToken).where(RefreshToken.token_hash == token_hash)
            )
            if row is None or row.revoked_at is not None or row.expires_at < now:
                raise AuthenticationError("Refresh token inválido o expirado")

            user = self._user_repo.get_by_id(session, row.user_id)
            if user is None or not user.is_active:
                raise AuthenticationError("Usuario inactivo o inexistente")

            memberships = self._user_repo.list_active_memberships(session, user.id)
            active_tenant_id: UUID | None = None
            active_role: str | None = None

            if row.tenant_id is not None:
                matched = next((m for m in memberships if m.tenant_id == row.tenant_id), None)
                if matched is None:
                    raise AuthorizationError("Membresía de empresa revocada o inexistente")
                active_tenant_id = matched.tenant_id
                active_role = matched.role
            elif len(memberships) == 1:
                active_tenant_id = memberships[0].tenant_id
                active_role = memberships[0].role

            # Rotación estricta: revoca el refresh token usado y emite uno nuevo
            row.revoked_at = now
            access_token = create_access_token(
                user_id=user.id,
                tenant_id=active_tenant_id,
                role=active_role,
                is_platform_admin=user.is_platform_admin,
                token_version=user.token_version,
            )
            new_refresh = self._issue_refresh_token(
                session,
                user_id=user.id,
                tenant_id=active_tenant_id,
            )
            session.add(
                PlatformAuditLog(
                    actor_user_id=user.id,
                    target_tenant_id=active_tenant_id,
                    action="TOKEN_REFRESH",
                    entity_type="auth",
                    ip_address=_normalize_ip(ip_address_raw),
                )
            )
            session.commit()

            return TokenResponse(
                access_token=access_token,
                refresh_token=new_refresh,
                active_tenant_id=active_tenant_id,
                active_role=active_role,
                memberships=[_to_membership_out(m) for m in memberships],
            )

    def logout(self, raw_refresh_token: str | None) -> None:
        if not raw_refresh_token:
            return
        token_hash = hash_refresh_token(raw_refresh_token)
        with open_global_session() as session:
            row = session.scalar(
                select(RefreshToken).where(RefreshToken.token_hash == token_hash)
            )
            if row is not None and row.revoked_at is None:
                row.revoked_at = datetime.now(UTC)
                session.commit()

    def switch_tenant(self, principal: TokenPayload, target_tenant_id: UUID) -> TokenResponse:
        with open_global_session() as session:
            user = self._user_repo.get_by_id(session, principal.user_id)
            if user is None or not user.is_active:
                raise AuthenticationError("Usuario inactivo o inexistente")

            memberships = self._user_repo.list_active_memberships(session, user.id)
            matched = next((m for m in memberships if m.tenant_id == target_tenant_id), None)
            if matched is None:
                raise AuthorizationError("No tiene acceso activo a la empresa solicitada")

            access_token = create_access_token(
                user_id=user.id,
                tenant_id=matched.tenant_id,
                role=matched.role,
                is_platform_admin=user.is_platform_admin,
                token_version=user.token_version,
            )
            refresh_token = self._issue_refresh_token(
                session,
                user_id=user.id,
                tenant_id=matched.tenant_id,
            )
            session.commit()

            return TokenResponse(
                access_token=access_token,
                refresh_token=refresh_token,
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
