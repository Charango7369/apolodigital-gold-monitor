"""Hashing y verificación segura de contraseñas mediante Argon2id."""

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=2,
    hash_len=32,
    salt_len=16,
)


def hash_password(plain_password: str) -> str:
    """Genera un hash Argon2id con sal aleatoria única."""
    if not plain_password:
        raise ValueError("La contraseña no puede estar vacía")
    return _hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verifica una contraseña plana contra su hash Argon2id."""
    if not plain_password or not password_hash:
        return False
    try:
        return _hasher.verify(password_hash, plain_password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    """Indica si el hash debe actualizarse a los parámetros actuales."""
    return _hasher.check_needs_rehash(password_hash)
