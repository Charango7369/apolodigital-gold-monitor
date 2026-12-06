import { apiRequest } from "./http";
import type { CurrentUser, TokenResponse } from "../types/api";

export const authService = {
  login(email: string, password: string, tenantId?: string): Promise<TokenResponse> {
    return apiRequest<TokenResponse>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password, tenant_id: tenantId ?? null }),
    });
  },

  refresh(refreshToken: string): Promise<TokenResponse> {
    return apiRequest<TokenResponse>("/api/v1/auth/refresh", {
      method: "POST",
      body: JSON.stringify({ refresh_token: refreshToken }),
    });
  },

  logout(refreshToken: string | null): Promise<void> {
    return apiRequest<void>("/api/v1/auth/logout", {
      method: "POST",
      body: JSON.stringify({ refresh_token: refreshToken }),
    });
  },

  switchTenant(token: string, tenantId: string): Promise<TokenResponse> {
    return apiRequest<TokenResponse>("/api/v1/auth/switch-tenant", {
      method: "POST",
      token,
      body: JSON.stringify({ tenant_id: tenantId }),
    });
  },

  getMe(token: string): Promise<CurrentUser> {
    return apiRequest<CurrentUser>("/api/v1/auth/me", { token });
  },
};
