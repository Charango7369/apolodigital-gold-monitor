import { apiRequest } from "./http";
import type {
  AdminTenantSummary,
  CurrentSubscriptionResponse,
  PlanCatalog,
  PlanCode,
  TenantDetail,
} from "../types/api";

export const planService = {
  listPlans(): Promise<PlanCatalog[]> {
    return apiRequest<PlanCatalog[]>("/api/v1/plans");
  },

  getCurrentTenantDetail(token: string): Promise<{ tenant: TenantDetail }> {
    return apiRequest<{ tenant: TenantDetail }>("/api/v1/tenants/current", { token });
  },

  getCurrentSubscription(token: string): Promise<CurrentSubscriptionResponse> {
    return apiRequest<CurrentSubscriptionResponse>("/api/v1/subscriptions/current", { token });
  },

  updateBranding(
    token: string,
    payload: { commercial_name?: string; logo_url?: string | null },
  ): Promise<TenantDetail> {
    return apiRequest<TenantDetail>("/api/v1/tenants/current/branding", {
      method: "PATCH",
      token,
      body: JSON.stringify(payload),
    });
  },

  adminListTenants(token: string): Promise<AdminTenantSummary[]> {
    return apiRequest<AdminTenantSummary[]>("/api/v1/admin/tenants", { token });
  },

  adminUpdateSubscription(
    token: string,
    tenantId: string,
    payload: { plan_code: PlanCode; status: "ACTIVE" | "SUSPENDED" | "PAST_DUE" },
  ): Promise<AdminTenantSummary> {
    return apiRequest<AdminTenantSummary>(`/api/v1/admin/tenants/${tenantId}/subscription`, {
      method: "PATCH",
      token,
      body: JSON.stringify(payload),
    });
  },
};
