import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { useAuth } from "./AuthContext";
import { planService } from "../services/planService";
import type { CurrentSubscriptionResponse, TenantDetail } from "../types/api";

interface TenantContextValue {
  tenant: TenantDetail | null;
  subscription: CurrentSubscriptionResponse | null;
  isPlatformAdmin: boolean;
  refreshTenant: () => Promise<void>;
}

const TenantContext = createContext<TenantContextValue>({
  tenant: null,
  subscription: null,
  isPlatformAdmin: false,
  refreshTenant: async () => undefined,
});

/** Proveedor de contexto del tenant activo: branding (nombre, logo) y plan/cuotas SaaS. */
export function TenantProvider({ children }: { children: ReactNode }) {
  const { token, user } = useAuth();
  const [tenant, setTenant] = useState<TenantDetail | null>(null);
  const [subscription, setSubscription] = useState<CurrentSubscriptionResponse | null>(null);

  const refreshTenant = useCallback(async () => {
    if (!token || !user?.active_tenant_id) {
      setTenant(null);
      setSubscription(null);
      return;
    }
    try {
      const [detail, sub] = await Promise.all([
        planService.getCurrentTenantDetail(token),
        planService.getCurrentSubscription(token),
      ]);
      setTenant(detail.tenant);
      setSubscription(sub);
    } catch {
      // No bloquear renderizado si falla la carga secundaria de branding/plan
    }
  }, [token, user?.active_tenant_id]);

  useEffect(() => {
    void refreshTenant();
  }, [refreshTenant]);

  return (
    <TenantContext.Provider
      value={{
        tenant,
        subscription,
        isPlatformAdmin: Boolean(user?.is_platform_admin),
        refreshTenant,
      }}
    >
      {children}
    </TenantContext.Provider>
  );
}

export function useTenant(): TenantContextValue {
  return useContext(TenantContext);
}
