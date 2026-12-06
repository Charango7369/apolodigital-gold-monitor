import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { authService } from "../services/authService";
import type { CurrentUser, TenantMembership, TenantRole } from "../types/api";

const TOKEN_STORAGE_KEY = "goldmonitor_access_token";
const REFRESH_STORAGE_KEY = "goldmonitor_refresh_token";

interface AuthContextValue {
  token: string | null;
  user: CurrentUser | null;
  loading: boolean;
  activeMembership: TenantMembership | null;
  activeRole: TenantRole | null;
  login: (email: string, password: string) => Promise<void>;
  switchTenant: (tenantId: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(() =>
    localStorage.getItem(TOKEN_STORAGE_KEY),
  );
  const [user, setUser] = useState<CurrentUser | null>(null);
  const [loading, setLoading] = useState<boolean>(Boolean(localStorage.getItem(TOKEN_STORAGE_KEY)));

  const logout = useCallback(() => {
    const savedRefresh = localStorage.getItem(REFRESH_STORAGE_KEY);
    if (savedRefresh) {
      void authService.logout(savedRefresh).catch(() => undefined);
    }
    localStorage.removeItem(TOKEN_STORAGE_KEY);
    localStorage.removeItem(REFRESH_STORAGE_KEY);
    setToken(null);
    setUser(null);
    setLoading(false);
  }, []);

  const refreshProfile = useCallback(
    async (activeToken: string) => {
      try {
        const me = await authService.getMe(activeToken);
        setUser(me);
      } catch {
        const savedRefresh = localStorage.getItem(REFRESH_STORAGE_KEY);
        if (savedRefresh) {
          try {
            const rotated = await authService.refresh(savedRefresh);
            localStorage.setItem(TOKEN_STORAGE_KEY, rotated.access_token);
            if (rotated.refresh_token) {
              localStorage.setItem(REFRESH_STORAGE_KEY, rotated.refresh_token);
            }
            setToken(rotated.access_token);
            const me = await authService.getMe(rotated.access_token);
            setUser(me);
            return;
          } catch {
            // Fall through to logout
          }
        }
        logout();
      } finally {
        setLoading(false);
      }
    },
    [logout],
  );

  useEffect(() => {
    if (token) {
      void refreshProfile(token);
    } else {
      setLoading(false);
    }
  }, [token, refreshProfile]);

  const login = useCallback(async (email: string, password: string) => {
    const resp = await authService.login(email, password);
    localStorage.setItem(TOKEN_STORAGE_KEY, resp.access_token);
    if (resp.refresh_token) {
      localStorage.setItem(REFRESH_STORAGE_KEY, resp.refresh_token);
    }
    setToken(resp.access_token);
    const me = await authService.getMe(resp.access_token);
    setUser(me);
  }, []);

  const switchTenant = useCallback(
    async (tenantId: string) => {
      if (!token) return;
      const resp = await authService.switchTenant(token, tenantId);
      localStorage.setItem(TOKEN_STORAGE_KEY, resp.access_token);
      if (resp.refresh_token) {
        localStorage.setItem(REFRESH_STORAGE_KEY, resp.refresh_token);
      }
      setToken(resp.access_token);
      const me = await authService.getMe(resp.access_token);
      setUser(me);
    },
    [token],
  );

  const activeMembership =
    user?.memberships.find((m) => m.tenant_id === user.active_tenant_id) ?? null;

  return (
    <AuthContext.Provider
      value={{
        token,
        user,
        loading,
        activeMembership,
        activeRole: user?.active_role ?? null,
        login,
        switchTenant,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth debe usarse dentro de AuthProvider");
  }
  return ctx;
}
