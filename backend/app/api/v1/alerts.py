"""Router API v1 de reglas y bandeja interna de alertas por empresa."""

from ipaddress import ip_address
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status

from app.core.constants import ADMIN_ROLES, WRITER_ROLES
from app.schemas.alerts import (
    AlertEventOut,
    AlertRuleCreateRequest,
    AlertRuleOut,
    AlertRuleUpdateRequest,
)
from app.security.dependencies import require_roles, require_tenant_context
from app.security.jwt import TokenPayload
from app.services.alert_service import AlertService

router = APIRouter(prefix="/alerts", tags=["alerts"])
_require_writer = require_roles(*WRITER_ROLES)
_require_admin = require_roles(*ADMIN_ROLES)


def _extract_client_ip(request: Request) -> str | None:
    if not request.client or not request.client.host:
        return None
    try:
        return str(ip_address(request.client.host))
    except ValueError:
        return None


@router.get("/rules", response_model=list[AlertRuleOut])
def list_alert_rules(
    principal: Annotated[TokenPayload, Depends(require_tenant_context)],
) -> list[AlertRuleOut]:
    assert principal.tenant_id is not None
    return AlertService().list_rules(tenant_id=principal.tenant_id)


@router.post("/rules", response_model=AlertRuleOut, status_code=status.HTTP_201_CREATED)
def create_alert_rule(
    payload: AlertRuleCreateRequest,
    request: Request,
    principal: Annotated[TokenPayload, Depends(_require_writer)],
) -> AlertRuleOut:
    assert principal.tenant_id is not None
    return AlertService().create_rule(
        tenant_id=principal.tenant_id,
        actor_user_id=principal.user_id,
        payload=payload,
        ip_address=_extract_client_ip(request),
    )


@router.patch("/rules/{rule_id}", response_model=AlertRuleOut)
def update_alert_rule(
    rule_id: UUID,
    payload: AlertRuleUpdateRequest,
    request: Request,
    principal: Annotated[TokenPayload, Depends(_require_writer)],
) -> AlertRuleOut:
    assert principal.tenant_id is not None
    return AlertService().update_rule(
        tenant_id=principal.tenant_id,
        actor_user_id=principal.user_id,
        rule_id=rule_id,
        payload=payload,
        ip_address=_extract_client_ip(request),
    )


@router.delete("/rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_alert_rule(
    rule_id: UUID,
    request: Request,
    principal: Annotated[TokenPayload, Depends(_require_admin)],
) -> None:
    assert principal.tenant_id is not None
    AlertService().delete_rule(
        tenant_id=principal.tenant_id,
        actor_user_id=principal.user_id,
        rule_id=rule_id,
        ip_address=_extract_client_ip(request),
    )


@router.get("/events", response_model=list[AlertEventOut])
def list_alert_events(
    principal: Annotated[TokenPayload, Depends(require_tenant_context)],
    unread_only: Annotated[bool, Query()] = False,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
) -> list[AlertEventOut]:
    assert principal.tenant_id is not None
    return AlertService().list_events(
        tenant_id=principal.tenant_id,
        unread_only=unread_only,
        limit=limit,
    )


@router.post("/events/{event_id}/read", response_model=AlertEventOut)
def mark_alert_event_read(
    event_id: UUID,
    principal: Annotated[TokenPayload, Depends(require_tenant_context)],
) -> AlertEventOut:
    assert principal.tenant_id is not None
    return AlertService().mark_event_read(
        tenant_id=principal.tenant_id,
        user_id=principal.user_id,
        event_id=event_id,
    )
