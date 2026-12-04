"""Constantes de dominio y matemáticas de precisión exacta."""

from decimal import Decimal

TROY_OUNCE_IN_GRAMS: Decimal = Decimal("31.1034768")

THEORETICAL_PURITY_FACTORS: dict[str, Decimal] = {
    "24K": Decimal("1.0000"),
    "22K": Decimal("0.9167"),
    "18K": Decimal("0.7500"),
    "14K": Decimal("0.5833"),
    "10K": Decimal("0.4167"),
}

TENANT_ROLES: tuple[str, ...] = ("OWNER", "ADMIN", "ANALYST", "VIEWER")
ADMIN_ROLES: frozenset[str] = frozenset({"OWNER", "ADMIN"})
WRITER_ROLES: frozenset[str] = frozenset({"OWNER", "ADMIN", "ANALYST"})
