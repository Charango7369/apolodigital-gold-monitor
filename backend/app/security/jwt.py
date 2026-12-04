"""Emisión y validación de tokens JWT para sesión y contexto de tenant."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import jwt
from jwt import InvalidTokenError

from app.core.config import get_settings
from app.core.exceptions import AuthenticationError


@dataclass(frozen=True, slots=True)
class TokenPayload:
    """Datos autenticados extraídos de un JWT validado."""

    user_id: UUID
    tenant_id: UUID | None
    role: str | None
    is_platform_admin: bool
    jti: str
    token_type: str


def create_access_token(
    *,
    user_id: UUID,
    tenant_id: UUID | None,
    role: str | None,
    is_platform_admin: bool = False,
    token_type: str = "access",
    expires_minutes: int | None = None,
) -> str:
    """Emite un JWT firmado con identidad de usuario y tenant opcional."""
    settings = get_settings()
    now = datetime.now(UTC)
    ttl = (
        expires_minutes
        if expires_minutes is not None
        else settings.jwt_access_token_expire_minutes
    )
    claims: dict[str, Any] = {
        "sub": str(user_id),
        "tid": str(tenant_id) if tenant_id is not None else None,
        "role": role,
        "adm": is_platform_admin,
        "type": token_type,
        "jti": str(uuid4()),
        "iat": now,
        "exp": now + timedelta(minutes=ttl),
    }
    return jwt.encode(claims, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> TokenPayload:
    """Decodifica y valida firma y expiración de un JWT."""
    settings = get_settings()
    try:
        data = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
        raw_tid = data.get("tid")
        return TokenPayload(
            user_id=UUID(str(data["sub"])),
            tenant_id=UUID(str(raw_tid)) if raw_tid else None,
            role=data.get("role"),
            is_platform_admin=bool(data.get("adm", False)),
            jti=str(data["jti"]),
            token_type=str(data.get("type", "access")),
        )
    except (InvalidTokenError, KeyError, ValueError) as exc:
        raise AuthenticationError("Token de acceso inválido o expirado") from exc
