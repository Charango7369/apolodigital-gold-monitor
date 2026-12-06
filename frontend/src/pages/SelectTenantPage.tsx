import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Building2, LogOut } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useSunlightMode } from "../context/ThemeContext";
import { ApiError } from "../services/http";

export function SelectTenantPage() {
  const { user, switchTenant, logout } = useAuth();
  const { sunlight } = useSunlightMode();
  const navigate = useNavigate();
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const handleSelect = async (tenantId: string) => {
    setError(null);
    setBusyId(tenantId);
    try {
      await switchTenant(tenantId);
      navigate("/");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo seleccionar la empresa");
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div
      className="flex min-h-screen items-center justify-center px-4 py-6"
      style={{
        backgroundColor: "var(--apolo-bg-canvas)",
        color: "var(--apolo-text-primary)",
      }}
    >
      <div
        className={`w-full max-w-lg rounded-2xl p-6 sm:p-8 ${
          sunlight
            ? "border-2 border-slate-300 bg-white shadow-xl"
            : "border border-blue-500/25 bg-[#0d2347] shadow-2xl"
        }`}
      >
        <h1 className="font-display text-xl font-extrabold">Seleccione una Empresa</h1>
        <p className="mt-1 text-sm" style={{ color: "var(--apolo-text-muted)" }}>
          Su cuenta ({user?.email}) tiene acceso a múltiples empresas aisladas.
        </p>

        {error && (
          <div className="mt-4 rounded-xl border-2 border-rose-500/60 bg-rose-500/15 p-3 text-sm font-medium text-rose-400">
            {error}
          </div>
        )}

        <div className="mt-6 space-y-3">
          {user?.memberships.map((m) => (
            <button
              key={m.tenant_id}
              type="button"
              disabled={busyId === m.tenant_id}
              onClick={() => void handleSelect(m.tenant_id)}
              className={`flex min-h-[60px] w-full items-center justify-between gap-3 rounded-xl border p-4 text-left transition ${
                sunlight
                  ? "border-2 border-slate-300 bg-slate-50 hover:border-[#1d4ed8]"
                  : "border-blue-500/25 bg-[#0a1628] hover:border-[#f0b429]"
              }`}
            >
              <div className="flex items-center gap-3">
                <Building2 className="h-5 w-5 shrink-0 text-[#f0b429]" />
                <div>
                  <p className="font-semibold">{m.commercial_name}</p>
                  <p className="text-xs" style={{ color: "var(--apolo-text-muted)" }}>
                    Plaza principal: {m.city_focus}
                  </p>
                </div>
              </div>
              <span
                className="rounded-lg px-2.5 py-1 font-mono text-xs font-bold"
                style={{
                  backgroundColor: sunlight ? "#fef3c7" : "rgba(240, 180, 41, 0.15)",
                  color: "var(--apolo-gold-text)",
                }}
              >
                {m.role}
              </span>
            </button>
          ))}
        </div>

        {user?.memberships.length === 0 && (
          <p className="mt-4 text-sm font-medium" style={{ color: "var(--apolo-gold-text)" }}>
            No tiene membresías activas asignadas. Contacte a su administrador.
          </p>
        )}

        <button
          type="button"
          onClick={logout}
          className={`mt-6 inline-flex min-h-[48px] items-center gap-2 rounded-xl border px-4 text-sm font-semibold transition ${
            sunlight
              ? "border-slate-400 text-[#0a1628] hover:bg-slate-100"
              : "border-blue-400/30 text-[#c8deff] hover:bg-[#112b54]"
          }`}
        >
          <LogOut className="h-4 w-4" />
          Cerrar sesión
        </button>
      </div>
    </div>
  );
}
