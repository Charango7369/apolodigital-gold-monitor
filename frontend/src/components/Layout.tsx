import { Link, useLocation, useNavigate } from "react-router-dom";
import type { ReactNode } from "react";
import { Bell, Calculator, Coins, LogOut, RefreshCw, SlidersHorizontal } from "lucide-react";
import { useAuth } from "../context/AuthContext";

export function Layout({ children }: { children: ReactNode }) {
  const { user, activeMembership, activeRole, switchTenant, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  const handleTenantChange = async (tenantId: string) => {
    await switchTenant(tenantId);
  };

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  const navLinkClass = (path: string) =>
    `inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition ${
      location.pathname === path
        ? "bg-amber-500/20 text-amber-300"
        : "text-slate-300 hover:bg-slate-800 hover:text-white"
    }`;

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800 bg-slate-900/80 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-3">
          <div className="flex items-center gap-6">
            <Link to="/" className="flex items-center gap-2 text-amber-400">
              <Coins className="h-6 w-6" />
              <span className="text-base font-bold tracking-tight text-white">
                ApoloDigital <span className="text-amber-400">Gold Monitor</span>
              </span>
            </Link>
            <nav className="flex items-center gap-2">
              <Link to="/" className={navLinkClass("/")}>
                Dashboard
              </Link>
              <Link to="/exchange-rates" className={navLinkClass("/exchange-rates")}>
                <SlidersHorizontal className="h-4 w-4" />
                Tipos de Cambio
              </Link>
              <Link to="/alerts" className={navLinkClass("/alerts")}>
                <Bell className="h-4 w-4" />
                Alertas
              </Link>
              <Link to="/commercial" className={navLinkClass("/commercial")}>
                <Calculator className="h-4 w-4" />
                Simulador
              </Link>
            </nav>
          </div>

          <div className="flex items-center gap-3">
            {user && user.memberships.length > 1 ? (
              <div className="flex items-center gap-1.5">
                <RefreshCw className="h-3.5 w-3.5 text-slate-400" />
                <select
                  aria-label="Seleccionar empresa"
                  value={user.active_tenant_id ?? ""}
                  onChange={(e) => void handleTenantChange(e.target.value)}
                  className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1 text-xs text-slate-200"
                >
                  {user.memberships.map((m) => (
                    <option key={m.tenant_id} value={m.tenant_id}>
                      {m.commercial_name} ({m.city_focus})
                    </option>
                  ))}
                </select>
              </div>
            ) : (
              activeMembership && (
                <span className="rounded-lg border border-slate-700 bg-slate-800/70 px-2.5 py-1 text-xs text-slate-200">
                  {activeMembership.commercial_name} · {activeMembership.city_focus}
                </span>
              )
            )}
            {activeRole && (
              <span className="rounded bg-slate-800 px-2 py-0.5 text-xs font-mono text-amber-300">
                {activeRole}
              </span>
            )}
            <button
              type="button"
              onClick={handleLogout}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-700 px-2.5 py-1 text-xs text-slate-300 hover:bg-slate-800 hover:text-white"
            >
              <LogOut className="h-3.5 w-3.5" />
              Salir
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-6">{children}</main>
    </div>
  );
}
