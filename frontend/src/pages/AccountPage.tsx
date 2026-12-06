import { useNavigate } from "react-router-dom";
import { Building2, ChevronRight, LogOut, Moon, SlidersHorizontal, Sun, User } from "lucide-react";
import { Layout } from "../components/Layout";
import { useAuth } from "../context/AuthContext";
import { useSunlightMode } from "../context/ThemeContext";

/** Pantalla de cuenta móvil para cambiar empresa, activar Modo Exterior y acceder a configuración. */
export function AccountPage() {
  const { user, activeMembership, activeRole, switchTenant, logout } = useAuth();
  const { sunlight, toggleSunlight } = useSunlightMode();
  const navigate = useNavigate();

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
              sunlight
                ? "bg-[#1d4ed8] text-white"
                : "bg-blue-500/20 text-[#c8deff]"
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
