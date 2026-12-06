"""Exportación centralizada de modelos ORM para SQLAlchemy y Alembic."""

from app.models.global_models import (
    LoginAttempt,
    MarketQuote,
    MarketQuoteFetch,
    OfficialExchangeRate,
    PlanCatalog,
    PlatformAuditLog,
    Provider,
    PurityCatalog,
    RefreshToken,
    User,
)
from app.models.tenant_models import (
    Tenant,
    TenantAlertEvent,
    TenantAlertRule,
    TenantAuditLog,
    TenantExchangeRate,
    TenantPricingSetting,
    TenantSimulation,
    TenantSubscription,
    TenantUser,
)

__all__ = [
    "LoginAttempt",
    "MarketQuote",
    "MarketQuoteFetch",
    "OfficialExchangeRate",
    "PlanCatalog",
    "PlatformAuditLog",
    "Provider",
    "PurityCatalog",
    "RefreshToken",
    "Tenant",
    "TenantAlertEvent",
    "TenantAlertRule",
    "TenantAuditLog",
    "TenantExchangeRate",
    "TenantPricingSetting",
    "TenantSimulation",
    "TenantSubscription",
    "TenantUser",
    "User",
]
