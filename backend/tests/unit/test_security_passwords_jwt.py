"""Pruebas unitarias de seguridad: Argon2id y JWT."""

from uuid import uuid4

import pytest

from app.core.exceptions import AuthenticationError
from app.security.jwt import create_access_token, decode_access_token
from app.security.passwords import hash_password, verify_password


def test_argon2id_hash_and_verify() -> None:
    hashed = hash_password("OroSeguridad!2026")
    assert hashed.startswith("$argon2id$")
    assert verify_password("OroSeguridad!2026", hashed) is True
    assert verify_password("ClaveIncorrecta", hashed) is False
    assert verify_password("", hashed) is False


def test_argon2id_unique_salts() -> None:
    h1 = hash_password("MismaClave!2026")
    h2 = hash_password("MismaClave!2026")
    assert h1 != h2


def test_jwt_roundtrip_preserves_user_tenant_and_role() -> None:
    uid = uuid4()
    tid = uuid4()
    token = create_access_token(
        user_id=uid,
        tenant_id=tid,
        role="OWNER",
        is_platform_admin=False,
    )
    decoded = decode_access_token(token)
    assert decoded.user_id == uid
    assert decoded.tenant_id == tid
    assert decoded.role == "OWNER"
    assert decoded.is_platform_admin is False


def test_jwt_expired_raises_authentication_error() -> None:
    token = create_access_token(
        user_id=uuid4(),
        tenant_id=None,
        role=None,
        expires_minutes=-1,
    )
    with pytest.raises(AuthenticationError):
        decode_access_token(token)


def test_jwt_tampered_raises_authentication_error() -> None:
    token = create_access_token(user_id=uuid4(), tenant_id=None, role=None)
    tampered = token[:-4] + "ABCD"
    with pytest.raises(AuthenticationError):
        decode_access_token(tampered)
