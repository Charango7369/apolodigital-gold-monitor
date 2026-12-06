import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import {
  Building2,
  ChevronRight,
  Crown,
  LogOut,
  Moon,
  Shield,
  SlidersHorizontal,
  Sun,
  User,
} from "lucide-react";
import { Layout } from "../components/Layout";
import { useAuth } from "../context/AuthContext";
import { useTenant } from "../context/TenantContext";
import { useSunlightMode } from "../context/ThemeContext";
import { planService } from "../services/planService";

/** Pantalla de cuenta móvil para empresa, plan SaaS, branding, Modo Exterior y administración. */
export function AccountPage() {
  const { token, user, activeMembership, activeRole, switchTenant, logout } = useAuth();
  const { tenant, subscription, refreshTenant } = useTenant();
  const { sunlight, toggleSunlight } = useSunlightMode();
  const navigate = useNavigate();

  const canManageTenant = activeRole === "OWNER" || activeRole === "ADMIN";
  const [logoUrl, setLogoUrl] = useState(tenant?.logo_url ?? "");
  const [brandSaved, setBrandSaved] = useState(false);

  const handleSaveBranding = async (e: FormEvent) => {
    e.preventDefault();
    if (!token) return;
    await planService.updateBranding(token, { logo_url: logoUrl.trim() || null });
    setBrandSaved(true);
    await refreshTenant();
  };

  const cardClass = sunlight
    ? "rounded-2xl border-2 border-slate-300 bg-white p-4 shadow-sm"
    : "rounded-2xl border border-blue-500/25 bg-[#0d2347] p-4";

  return (
    <Layout>
      <div className="mx-auto max-w-xl space-y-4">
        <div className={cardClass}>
          <div className="flex items-center gap-3">
            <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-[#1a4fd6] text-white">
              <User className="h-6 w-6" />
            </div>
            <div className="min-w-0 flex-1">
              <p className="font-display truncate text-lg font-bold">
                {user?.full_name ?? "Operador"}
              </p>
              <p className="truncate text-xs" style={{ color: "var(--apolo-text-muted)" }}>
                {user?.email}
              </p>
            </div>
            {activeRole && (
              <span
                className="rounded-lg px-2.5 py-1 font-mono text-xs font-bold"
                style={{
                  backgroundColor: sunlight ? "#fef3c7" : "rgba(240, 180, 41, 0.15)",
                  color: "var(--apolo-gold-text)",
                }}
              >
                {activeRole}
              </span>
            )}
          </div>
        </div>

        {/* Plan y Cuotas de Suscripción */}
        {subscription && (
          <div className={cardClass}>
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Crown className="h-5 w-5 text-[#f0b429]" />
                <span className="font-display text-base font-bold">{subscription.plan.name}</span>
              </div>
              <span className="rounded-lg bg-emerald-500/20 px-2.5 py-1 text-xs font-extrabold text-emerald-400">
                {subscription.status}
              </span>
            </div>
            <div className="mt-3 grid grid-cols-3 gap-2 text-center text-xs">
              <div className="rounded-xl bg-black/15 p-2.5">
                <span className="block opacity-70">Usuarios</span>
                <strong className="font-mono text-sm">
                  {subscription.users_used} / {subscription.plan.max_users ?? "∞"}
                </strong>
              </div>
              <div className="rounded-xl bg-black/15 p-2.5">
                <span className="block opacity-70">Alertas</span>
                <strong className="font-mono text-sm">
                  {subscription.alerts_used} / {subscription.plan.max_alerts ?? "∞"}
                </strong>
              </div>
              <div className="rounded-xl bg-black/15 p-2.5">
                <span className="block opacity-70">Historial</span>
                <strong className="font-mono text-sm">
                  {subscription.plan.history_days ? `${subscription.plan.history_days}d` : "∞"}
                </strong>
              </div>
            </div>
          </div>
        )}

        <div className={cardClass}>
          <div className="mb-2 flex items-center gap-2 text-xs font-bold uppercase tracking-wide opacity-80">
            <Building2 className="h-4 w-4 text-[#f0b429]" />
            <span>Empresa Activa</span>
          </div>
          {user && user.memberships.length > 1 ? (
            <select
              aria-label="Cambiar empresa"
              value={user.active_tenant_id ?? ""}
              onChange={(e) => void switchTenant(e.target.value)}
              className={`min-h-[52px] w-full rounded-xl border px-3 text-base font-medium ${
                sunlight
                  ? "border-2 border-slate-400 bg-white text-[#0a1628]"
                  : "border-blue-400/30 bg-[#0a1628] text-white"
              }`}
            >
              {user.memberships.map((m) => (
                <option key={m.tenant_id} value={m.tenant_id}>
                  {m.commercial_name} ({m.city_focus})
                </option>
              ))}
            </select>
          ) : (
            <p className="text-base font-semibold">
              {activeMembership?.commercial_name} · {activeMembership?.city_focus}
            </p>
          )}
        </div>

        {canManageTenant && (
          <form onSubmit={(e) => void handleSaveBranding(e)} className={`${cardClass} space-y-2`}>
            <label
              htmlFor="logo-url"
              className="block text-xs font-bold uppercase tracking-wide opacity-80"
            >
              URL del Logo de Empresa (opcional)
            </label>
            <div className="flex gap-2">
              <input
                id="logo-url"
                type="url"
                placeholder="https://..."
                value={logoUrl}
                onChange={(e) => setLogoUrl(e.target.value)}
                className={`min-h-[48px] flex-1 rounded-xl border px-3 text-sm ${
                  sunlight
                    ? "border-2 border-slate-400 bg-white text-[#0a1628]"
                    : "border-blue-400/30 bg-[#0a1628] text-white"
                }`}
              />
              <button
                type="submit"
                className="min-h-[48px] rounded-xl bg-[#1a4fd6] px-4 text-xs font-bold text-white"
              >
                {brandSaved ? "Guardado" : "Guardar"}
              </button>
            </div>
          </form>
        )}

        <button
          type="button"
          onClick={toggleSunlight}
          className={`${cardClass} flex min-h-[60px] w-full items-center justify-between text-left transition`}
        >
          <div className="flex items-center gap-3">
            {sunlight ? (
              <Moon className="h-5 w-5 text-[#1d4ed8]" />
            ) : (
              <Sun className="h-5 w-5 text-[#f0b429]" />
            )}
            <div>
              <p className="text-base font-bold">Modo Exterior (Bajo Sol)</p>
              <p className="text-xs" style={{ color: "var(--apolo-text-muted)" }}>
                {sunlight ? "Activo · Alto contraste claro" : "Desactivado · Tema ApoloDigital"}
              </p>
            </div>
          </div>
          <span
            className={`rounded-full px-3 py-1 text-xs font-bold ${
              sunlight ? "bg-[#1d4ed8] text-white" : "bg-blue-500/20 text-[#c8deff]"
            }`}
          >
            {sunlight ? "ON" : "OFF"}
          </span>
        </button>

        <button
          type="button"
          onClick={() => navigate("/exchange-rates")}
          className={`${cardClass} flex min-h-[60px] w-full items-center justify-between text-left transition`}
        >
          <div className="flex items-center gap-3">
            <SlidersHorizontal className="h-5 w-5 text-[#f0b429]" />
            <div>
              <p className="text-base font-bold">Tipos de Cambio</p>
              <p className="text-xs" style={{ color: "var(--apolo-text-muted)" }}>
                Configurar BCB oficial o tasa privada de empresa
              </p>
            </div>
          </div>
          <ChevronRight className="h-5 w-5 opacity-60" />
        </button>

        {user?.is_platform_admin && (
          <button
            type="button"
            onClick={() => navigate("/platform")}
            className={`${cardClass} flex min-h-[60px] w-full items-center justify-between text-left transition`}
          >
            <div className="flex items-center gap-3">
              <Shield className="h-5 w-5 text-[#f0b429]" />
              <div>
                <p className="text-base font-bold">Panel SuperAdmin (/platform)</p>
                <p className="text-xs" style={{ color: "var(--apolo-text-muted)" }}>
                  Gestionar empresas, planes, usuarios y auditoría global
                </p>
              </div>
            </div>
            <ChevronRight className="h-5 w-5 opacity-60" />
          </button>
        )}

        <button
          type="button"
          onClick={() => {
            logout();
            navigate("/login");
          }}
          className="flex min-h-[52px] w-full items-center justify-center gap-2 rounded-2xl border-2 border-rose-500/50 bg-rose-500/10 text-base font-bold text-rose-400 transition hover:bg-rose-500/20"
        >
          <LogOut className="h-5 w-5" />
          Cerrar Sesión
        </button>
      </div>
    </Layout>
  );
}
