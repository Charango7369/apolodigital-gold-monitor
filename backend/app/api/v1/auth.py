"""Router API v1 de autenticación y cambio de empresa."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.schemas.auth import (
    CurrentUserResponse,
    LoginRequest,
    SwitchTenantRequest,
    TokenResponse,
)
from app.security.dependencies import get_current_principal
from app.security.jwt import TokenPayload
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest) -> TokenResponse:
    """Autentica al usuario y retorna sus membresías activas y token JWT."""
    return AuthService().login(payload)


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
