import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Building2 } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { ApiError } from "../services/http";

export function SelectTenantPage() {
  const { user, switchTenant, logout } = useAuth();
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
    <div className="flex min-h-screen items-center justify-center bg-slate-950 px-4">
      <div className="w-full max-w-lg rounded-2xl border border-slate-800 bg-slate-900 p-8">
        <h1 className="text-xl font-bold text-white">Seleccione una Empresa</h1>
        <p className="mt-1 text-sm text-slate-400">
          Su cuenta ({user?.email}) tiene acceso a múltiples empresas aisladas.
        </p>

        {error && (
          <div className="mt-4 rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-300">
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
              className="flex w-full items-center justify-between rounded-xl border border-slate-800 bg-slate-950/70 p-4 text-left transition hover:border-amber-500/60 hover:bg-slate-800/60"
            >
              <div className="flex items-center gap-3">
                <Building2 className="h-5 w-5 text-amber-400" />
                <div>
                  <p className="font-semibold text-white">{m.commercial_name}</p>
                  <p className="text-xs text-slate-400">Plaza principal: {m.city_focus}</p>
                </div>
              </div>
              <span className="rounded bg-slate-800 px-2.5 py-1 text-xs font-mono text-amber-300">
                {m.role}
              </span>
            </button>
          ))}
        </div>

        {user?.memberships.length === 0 && (
          <p className="mt-4 text-sm text-amber-300">
            No tiene membresías activas asignadas. Contacte a su administrador.
          </p>
        )}

        <button
          type="button"
          onClick={logout}
          className="mt-6 text-xs text-slate-400 underline hover:text-slate-200"
        >
          Cerrar sesión
        </button>
      </div>
    </div>
  );
}
