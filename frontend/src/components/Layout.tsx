import { Link, useLocation, useNavigate } from "react-router-dom";
import type { ReactNode } from "react";
import {
  Bell,
  Calculator,
  ClipboardList,
  Coins,
  Home,
  LogOut,
  Moon,
  RefreshCw,
  SlidersHorizontal,
  Sun,
  User,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useTenant } from "../context/TenantContext";
import { useSunlightMode } from "../context/ThemeContext";

const MOBILE_TABS = [
  { to: "/", label: "Inicio", icon: Home, match: ["/"] },
  { to: "/simulate", label: "Simular", icon: Calculator, match: ["/simulate", "/commercial"] },
  { to: "/alerts", label: "Alertas", icon: Bell, match: ["/alerts"] },
  { to: "/history", label: "Historial", icon: ClipboardList, match: ["/history"] },
  { to: "/account", label: "Cuenta", icon: User, match: ["/account", "/exchange-rates"] },
] as const;

export function Layout({ children }: { children: ReactNode }) {
  const { user, activeMembership, activeRole, switchTenant, logout } = useAuth();
  const { tenant } = useTenant();
  const { sunlight, toggleSunlight } = useSunlightMode();
  const location = useLocation();
  const navigate = useNavigate();

  const handleTenantChange = async (tenantId: string) => {
    await switchTenant(tenantId);
  };

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  const desktopLinkClass = (paths: readonly string[]) => {
    const isActive = paths.includes(location.pathname);
    if (sunlight) {
      return `inline-flex min-h-[44px] items-center gap-1.5 rounded-xl px-3.5 text-sm font-semibold transition ${
        isActive
          ? "bg-[#1d4ed8] text-white"
          : "text-[#0a1628] hover:bg-slate-200"
      }`;
    }
    return `inline-flex min-h-[44px] items-center gap-1.5 rounded-xl px-3.5 text-sm font-medium transition ${
      isActive
        ? "bg-[#1a4fd6] text-white shadow-sm"
        : "text-[#c8deff] hover:bg-[#112b54] hover:text-white"
    }`;
  };

  const headerClass = sunlight
    ? "sticky top-0 z-30 border-b-2 border-slate-300 bg-white/95 backdrop-blur"
    : "sticky top-0 z-30 border-b border-blue-500/20 bg-[#0d2347]/90 backdrop-blur-md";

  const bottomNavClass = sunlight
    ? "fixed inset-x-0 bottom-0 z-40 border-t-2 border-slate-300 bg-white pb-[env(safe-area-inset-bottom)] md:hidden"
    : "fixed inset-x-0 bottom-0 z-40 border-t border-blue-500/25 bg-[#0d2347]/95 pb-[env(safe-area-inset-bottom)] backdrop-blur-lg md:hidden";

  return (
    <div
      className="min-h-screen pb-24 md:pb-8"
      style={{
        backgroundColor: "var(--apolo-bg-canvas)",
        color: "var(--apolo-text-primary)",
      }}
    >
      <header className={headerClass}>
        <div className="mx-auto flex h-14 max-w-7xl items-center justify-between gap-3 px-4 md:h-16">
          <div className="flex items-center gap-5">
            <Link to="/" className="flex items-center gap-2.5">
              {tenant?.logo_url ? (
                <img
                  src={tenant.logo_url}
                  alt={tenant.commercial_name}
                  className="h-9 w-9 rounded-xl object-cover"
                />
              ) : (
                <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#f0b429] text-[#0a1628]">
                  <Coins className="h-5 w-5" />
                </span>
              )}
              <div className="leading-tight">
                <span className="font-display block text-sm font-extrabold tracking-tight md:text-base">
                  {tenant?.commercial_name ?? "ApoloDigital"}{" "}
                  <span style={{ color: "var(--apolo-gold-text)" }}>Gold Monitor</span>
                </span>
                {(tenant || activeMembership) && (
                  <span
                    className="block text-[11px] font-medium md:hidden"
                    style={{ color: "var(--apolo-text-muted)" }}
                  >
                    {tenant?.plan_code ? `Plan ${tenant.plan_code} · ` : ""}
                    {activeMembership?.city_focus ?? tenant?.city_focus}
                  </span>
                )}
              </div>
            </Link>

            <nav aria-label="Navegación escritorio" className="hidden items-center gap-1 md:flex">
              <Link to="/" className={desktopLinkClass(["/"])}>
                Inicio
              </Link>
              <Link to="/simulate" className={desktopLinkClass(["/simulate", "/commercial"])}>
                <Calculator className="h-4 w-4" />
                Simulador
              </Link>
              <Link to="/history" className={desktopLinkClass(["/history"])}>
                <ClipboardList className="h-4 w-4" />
                Historial
              </Link>
              <Link to="/alerts" className={desktopLinkClass(["/alerts"])}>
                <Bell className="h-4 w-4" />
                Alertas
              </Link>
              <Link
                to="/exchange-rates"
                className={`${desktopLinkClass(["/exchange-rates"])} whitespace-nowrap`}
              >
                <SlidersHorizontal className="h-4 w-4" />
                Cambios
              </Link>
              <Link
                to="/account"
                className={desktopLinkClass(["/account", "/admin/tenants"])}
              >
                <User className="h-4 w-4" />
                Cuenta
              </Link>
            </nav>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={toggleSunlight}
              aria-label={sunlight ? "Cambiar a modo estándar" : "Activar modo exterior bajo sol"}
              className={`inline-flex min-h-[44px] items-center gap-1.5 rounded-xl px-3 text-xs font-bold transition ${
                sunlight
                  ? "border-2 border-[#0a1628] bg-amber-100 text-[#0a1628]"
                  : "border border-blue-400/30 bg-[#1a4fd6]/30 text-[#f0f6ff] hover:bg-[#1a4fd6]/50"
              }`}
            >
              {sunlight ? (
                <Moon className="h-4 w-4" />
              ) : (
                <Sun className="h-4 w-4 text-[#f0b429]" />
              )}
              <span>{sunlight ? "Normal" : "Sol"}</span>
            </button>

            <div className="hidden items-center gap-2 md:flex">
              {user && user.memberships.length > 1 ? (
                <div className="flex items-center gap-1.5">
                  <RefreshCw className="h-3.5 w-3.5 opacity-70" />
                  <select
                    aria-label="Seleccionar empresa"
                    value={user.active_tenant_id ?? ""}
                    onChange={(e) => void handleTenantChange(e.target.value)}
                    className={`min-h-[44px] rounded-xl border px-3 text-xs font-medium ${
                      sunlight
                        ? "border-slate-400 bg-white text-[#0a1628]"
                        : "border-blue-400/30 bg-[#0a1628] text-white"
                    }`}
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
                  <span
                    className="rounded-xl border px-3 py-2 text-xs font-medium"
                    style={{
                      borderColor: "var(--apolo-border)",
                      color: "var(--apolo-text-secondary)",
                    }}
                  >
                    {activeMembership.commercial_name} · {activeMembership.city_focus}
                  </span>
                )
              )}

              {tenant?.plan_code && (
                <span
                  className="rounded-lg border px-2 py-1 font-mono text-xs font-bold"
                  style={{
                    borderColor: "var(--apolo-border)",
                    color: "var(--apolo-text-secondary)",
                  }}
                >
                  {tenant.plan_code}
                </span>
              )}

              {activeRole && (
                <span
                  className="rounded-lg px-2.5 py-1.5 font-mono text-xs font-bold"
                  style={{
                    backgroundColor: sunlight ? "#fef3c7" : "rgba(240, 180, 41, 0.15)",
                    color: "var(--apolo-gold-text)",
                  }}
                >
                  {activeRole}
                </span>
              )}

              <button
                type="button"
                onClick={handleLogout}
                className={`inline-flex min-h-[44px] items-center gap-1.5 rounded-xl border px-3 text-xs font-semibold transition ${
                  sunlight
                    ? "border-slate-400 text-[#0a1628] hover:bg-slate-200"
                    : "border-blue-400/30 text-[#c8deff] hover:bg-[#112b54] hover:text-white"
                }`}
              >
                <LogOut className="h-4 w-4" />
                Salir
              </button>
            </div>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-4 md:py-6">{children}</main>

      <nav aria-label="Navegación móvil" className={bottomNavClass}>
        <div className="mx-auto grid max-w-lg grid-cols-5">
          {MOBILE_TABS.map(({ to, label, icon: Icon, match }) => {
            const isActive = (match as readonly string[]).includes(location.pathname);
            const activeClass = sunlight
              ? "text-[#1d4ed8] font-bold"
              : "text-[#f0b429] font-bold";
            const idleClass = sunlight
              ? "text-slate-600"
              : "text-[#c8deff]/75";

            return (
              <Link
                key={to}
                to={to}
                aria-current={isActive ? "page" : undefined}
                className={`flex min-h-[60px] flex-col items-center justify-center gap-1 text-[11px] transition ${
                  isActive ? activeClass : idleClass
                }`}
              >
                <Icon className="h-5 w-5" />
                <span>{label}</span>
              </Link>
            );
          })}
        </div>
      </nav>
    </div>
  );
}
