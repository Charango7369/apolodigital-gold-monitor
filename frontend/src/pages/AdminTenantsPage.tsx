import { useCallback, useEffect, useState } from "react";
import { Shield } from "lucide-react";
import { Layout } from "../components/Layout";
import { useAuth } from "../context/AuthContext";
import { useSunlightMode } from "../context/ThemeContext";
import { ApiError } from "../services/http";
import { planService } from "../services/planService";
import type { AdminTenantSummary, PlanCode } from "../types/api";

const PLANS: PlanCode[] = ["FREE", "BASIC", "PRO", "ENTERPRISE"];

/** Panel administrativo global (is_platform_admin) para gestionar planes y estado de tenants. */
export function AdminTenantsPage() {
  const { token, user } = useAuth();
  const { sunlight } = useSunlightMode();
  const [tenants, setTenants] = useState<AdminTenantSummary[]>([]);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!token || !user?.is_platform_admin) return;
    try {
      setTenants(await planService.adminListTenants(token));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Error cargando tenants");
    }
  }, [token, user?.is_platform_admin]);

  useEffect(() => {
    void load();
  }, [load]);

  const handlePlanChange = async (
    t: AdminTenantSummary,
    plan_code: PlanCode,
    status: "ACTIVE" | "SUSPENDED" | "PAST_DUE",
  ) => {
    if (!token) return;
    setError(null);
    try {
      await planService.adminUpdateSubscription(token, t.id, { plan_code, status });
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo actualizar suscripción");
    }
  };

  const cardClass = sunlight
    ? "rounded-2xl border-2 border-slate-300 bg-white p-4 shadow-sm"
    : "rounded-2xl border border-blue-500/25 bg-[#0d2347] p-4";

  return (
    <Layout>
      <div className="space-y-4">
        <div className="flex items-center gap-2.5">
          <Shield className="h-6 w-6 text-[#f0b429]" />
          <div>
            <h1 className="font-display text-xl font-extrabold md:text-2xl">
              Administración SaaS ({tenants.length} empresas)
            </h1>
            <p className="text-xs" style={{ color: "var(--apolo-text-muted)" }}>
              Gestión global de planes y suscripciones
            </p>
          </div>
        </div>

        {error && (
          <div
            role="alert"
            className="rounded-2xl border-2 border-rose-500/60 bg-rose-500/15 p-3.5 text-sm font-semibold text-rose-400"
          >
            {error}
          </div>
        )}

        <div className="grid gap-3 md:grid-cols-2">
          {tenants.map((t) => (
            <article key={t.id} className={`${cardClass} space-y-3`}>
              <div className="flex items-start justify-between gap-2">
                <div>
                  <p className="font-display text-base font-bold">{t.commercial_name}</p>
                  <p className="text-xs" style={{ color: "var(--apolo-text-muted)" }}>
                    {t.slug} · {t.city_focus}
                  </p>
                </div>
                <span
                  className={`rounded-lg px-2.5 py-1 text-xs font-extrabold ${
                    t.status === "ACTIVE"
                      ? "bg-emerald-500/20 text-emerald-400"
                      : "bg-rose-500/20 text-rose-400"
                  }`}
                >
                  {t.status}
                </span>
              </div>

              <div className="grid grid-cols-2 gap-2">
                <select
                  aria-label={`Plan de ${t.commercial_name}`}
                  value={t.plan_code}
                  onChange={(e) =>
                    void handlePlanChange(
                      t,
                      e.target.value as PlanCode,
                      t.status as "ACTIVE" | "SUSPENDED" | "PAST_DUE",
                    )
                  }
                  className={`min-h-[48px] rounded-xl border px-3 text-sm font-bold ${
                    sunlight
                      ? "border-2 border-slate-400 bg-white text-[#0a1628]"
                      : "border-blue-400/30 bg-[#0a1628] text-white"
                  }`}
                >
                  {PLANS.map((p) => (
                    <option key={p} value={p}>
                      Plan {p}
                    </option>
                  ))}
                </select>

                <button
                  type="button"
                  onClick={() =>
                    void handlePlanChange(
                      t,
                      t.plan_code,
                      t.status === "ACTIVE" ? "SUSPENDED" : "ACTIVE",
                    )
                  }
                  className={`min-h-[48px] rounded-xl text-xs font-extrabold ${
                    t.status === "ACTIVE"
                      ? "border border-rose-500/50 bg-rose-500/15 text-rose-400"
                      : "bg-[#1a4fd6] text-white"
                  }`}
                >
                  {t.status === "ACTIVE" ? "Suspender" : "Reactivar"}
                </button>
              </div>
            </article>
          ))}
        </div>
      </div>
    </Layout>
  );
}
