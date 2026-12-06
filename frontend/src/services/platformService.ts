import { apiRequest } from "./http";
import type { PlanCode } from "../types/api";

export interface PlatformTenantSummary {
  id: string;
  slug: string;
  legal_name: string;
  commercial_name: string;
  city_focus: string;
  status: string;
  plan_code: PlanCode;
  logo_url: string | null;
  expires_at: string | null;
  deleted_at: string | null;
  is_active: boolean;
  created_at: string;
  users_count: number;
  alerts_count: number;
}

export interface PlatformTenantCreateResponse {
  tenant: PlatformTenantSummary;
  owner_user_id: string;
  owner_email: string;
  temporary_password: string | null;
  must_change_password: boolean;
}

export interface PlatformAuditLog {
  id: string;
  actor_user_id: string | null;
  target_tenant_id: string | null;
  action: string;
  entity_type: string;
  entity_id: string | null;
  details_json: Record<string, unknown> | null;
  ip_address: string | null;
  created_at_utc: string;
}

export interface PlatformMetrics {
  total_tenants: number;
  active_tenants: number;
  suspended_tenants: number;
  deleted_tenants: number;
  total_users: number;
  plan_distribution: Record<string, number>;
  recent_audit_logs: PlatformAuditLog[];
}

export interface PlatformUser {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  is_platform_admin: boolean;
  must_change_password: boolean;
  created_at: string;
  memberships: {
    tenant_id: string;
    tenant_slug: string;
    commercial_name: string;
    role: string;
    is_active: boolean;
  }[];
}

export const platformService = {
  getMetrics(token: string): Promise<PlatformMetrics> {
    return apiRequest<PlatformMetrics>("/api/v1/platform/metrics", { token });
  },

  listTenants(token: string, search?: string): Promise<PlatformTenantSummary[]> {
    const qs = search ? `?search=${encodeURIComponent(search)}` : "";
    return apiRequest<PlatformTenantSummary[]>(`/api/v1/platform/tenants${qs}`, { token });
  },

  createTenant(
    token: string,
    payload: {
      slug: string;
      legal_name: string;
      commercial_name: string;
      city_focus: "La Paz" | "Apolo" | "Otro";
      plan_code: PlanCode;
      owner_full_name: string;
      owner_email: string;
    },
  ): Promise<PlatformTenantCreateResponse> {
    return apiRequest<PlatformTenantCreateResponse>("/api/v1/platform/tenants", {
      method: "POST",
      token,
      body: JSON.stringify(payload),
    });
  },

  updateTenantPlan(
    token: string,
    tenantId: string,
    plan_code: PlanCode,
  ): Promise<PlatformTenantSummary> {
    return apiRequest<PlatformTenantSummary>(`/api/v1/platform/tenants/${tenantId}`, {
      method: "PATCH",
      token,
      body: JSON.stringify({ plan_code }),
    });
  },

  suspendTenant(token: string, tenantId: string, reason: string): Promise<PlatformTenantSummary> {
    return apiRequest<PlatformTenantSummary>(`/api/v1/platform/tenants/${tenantId}/suspend`, {
      method: "POST",
      token,
      body: JSON.stringify({ reason }),
    });
  },

  reactivateTenant(token: string, tenantId: string, reason: string): Promise<PlatformTenantSummary> {
    return apiRequest<PlatformTenantSummary>(`/api/v1/platform/tenants/${tenantId}/reactivate`, {
      method: "POST",
      token,
      body: JSON.stringify({ reason }),
    });
  },

  softDeleteTenant(token: string, tenantId: string): Promise<PlatformTenantSummary> {
    return apiRequest<PlatformTenantSummary>(`/api/v1/platform/tenants/${tenantId}`, {
      method: "DELETE",
      token,
    });
  },

  listUsers(token: string, tenantId?: string): Promise<PlatformUser[]> {
    const qs = tenantId ? `?tenant_id=${encodeURIComponent(tenantId)}` : "";
    return apiRequest<PlatformUser[]>(`/api/v1/platform/users${qs}`, { token });
  },

  resetUserPassword(
    token: string,
    userId: string,
    payload: { new_password?: string | null; tenant_id?: string | null },
  ): Promise<{ success: boolean; message: string; temporary_password?: string | null }> {
    return apiRequest(`/api/v1/admin/users/${userId}/reset-password`, {
      method: "POST",
      token,
      body: JSON.stringify(payload),
    });
  },

  listAuditLogs(token: string, action?: string): Promise<PlatformAuditLog[]> {
    const qs = action ? `?action=${encodeURIComponent(action)}` : "";
    return apiRequest<PlatformAuditLog[]>(`/api/v1/platform/audit-logs${qs}`, { token });
  },
};
