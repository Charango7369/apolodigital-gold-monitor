"""Router API v1 de autenticación, refresh tokens y cambio de empresa."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, status

from app.schemas.auth import (
    CurrentUserResponse,
    LoginRequest,
    LogoutRequest,
    RefreshTokenRequest,
    SwitchTenantRequest,
    TokenResponse,
)
from app.security.dependencies import get_current_principal
from app.security.jwt import TokenPayload
from app.security.rate_limit import check_ip_rate_limit
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request) -> TokenResponse:
    """Autentica al usuario con rate limiting y registra intento en login_attempts."""
    client_ip = check_ip_rate_limit(request, scope="auth_login", max_requests=20, window_seconds=60)
    return AuthService().login(payload, ip_address_raw=client_ip)


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(payload: RefreshTokenRequest, request: Request) -> TokenResponse:
    """Rota el refresh token y emite un nuevo par access/refresh token."""
    client_ip = check_ip_rate_limit(
        request, scope="auth_refresh", max_requests=30, window_seconds=60
    )
    return AuthService().refresh(payload.refresh_token, ip_address_raw=client_ip)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(payload: LogoutRequest) -> None:
    """Revoca explícitamente el refresh token enviado."""
    AuthService().logout(payload.refresh_token)


@router.post("/switch-tenant", response_model=TokenResponse)
def switch_tenant(
    payload: SwitchTenantRequest,
    principal: Annotated[TokenPayload, Depends(get_current_principal)],
) -> TokenResponse:
    """Cambia la empresa activa verificando membresía en el backend."""
    return AuthService().switch_tenant(principal, payload.tenant_id)


@router.get("/me", response_model=CurrentUserResponse)
def get_me(
    principal: Annotated[TokenPayload, Depends(get_current_principal)],
) -> CurrentUserResponse:
    """Devuelve identidad, empresa activa y membresías del usuario."""
    return AuthService().get_me(principal)
