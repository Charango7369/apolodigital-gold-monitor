import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Bell, Check } from "lucide-react";
import { Layout } from "../components/Layout";
import { useAuth } from "../context/AuthContext";
import { alertService } from "../services/alertService";
import { ApiError } from "../services/http";
import type { AlertEvent, AlertRule, AlertRuleType } from "../types/api";

export function AlertsPage() {
  const { token, activeRole } = useAuth();
  const canWrite = activeRole === "OWNER" || activeRole === "ADMIN" || activeRole === "ANALYST";

  const [rules, setRules] = useState<AlertRule[]>([]);
  const [events, setEvents] = useState<AlertEvent[]>([]);
  const [name, setName] = useState("");
  const [ruleType, setRuleType] = useState<AlertRuleType>("UPPER_THRESHOLD");
  const [metricUnit, setMetricUnit] = useState<"USD_OZ" | "BOB_GRAM" | "PCT" | "COUNT">("USD_OZ");
  const [threshold, setThreshold] = useState("3800");
  const [hysteresis, setHysteresis] = useState("10");
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!token) return;
    try {
      const [r, ev] = await Promise.all([
        alertService.listRules(token),
        alertService.listEvents(token),
      ]);
      setRules(r);
      setEvents(ev);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Error cargando alertas");
    }
  }, [token]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    if (!token) return;
    setError(null);
    try {
      await alertService.createRule(token, {
        name,
        rule_type: ruleType,
        metric_unit: metricUnit,
        threshold_value: threshold,
        hysteresis_value: hysteresis,
        cooldown_minutes: 60,
      });
      setName("");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo crear la regla");
    }
  };

  const handleMarkRead = async (eventId: string) => {
    if (!token) return;
    await alertService.markEventRead(token, eventId);
    await load();
  };

  return (
    <Layout>
      <div className="space-y-6">
        <div className="flex items-center gap-2">
          <Bell className="h-6 w-6 text-amber-400" />
          <h1 className="text-2xl font-bold text-white">Alertas Internas de Empresa</h1>
        </div>

        {error && (
          <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-300">
            {error}
          </div>
        )}

        {canWrite && (
          <form
            onSubmit={(e) => void handleCreate(e)}
            className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 space-y-3"
          >
            <h2 className="text-sm font-semibold text-slate-200">Nueva Regla de Alerta</h2>
            <div className="grid gap-3 md:grid-cols-6">
              <input
                type="text"
                required
                placeholder="Nombre de regla"
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white md:col-span-2"
              />
              <select
                value={ruleType}
                onChange={(e) => setRuleType(e.target.value as AlertRuleType)}
                className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              >
                <option value="UPPER_THRESHOLD">Umbral Superior</option>
                <option value="LOWER_THRESHOLD">Umbral Inferior</option>
                <option value="TARGET_PRICE">Precio Objetivo</option>
                <option value="PERCENT_CHANGE">Variación %</option>
                <option value="ABSOLUTE_CHANGE">Variación Absoluta</option>
                <option value="STALE_DATA">Datos Obsoletos</option>
                <option value="FETCH_FAILURE">Fallo de Proveedor</option>
              </select>
              <select
                value={metricUnit}
                onChange={(e) =>
                  setMetricUnit(e.target.value as "USD_OZ" | "BOB_GRAM" | "PCT" | "COUNT")
                }
                className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              >
                <option value="USD_OZ">USD/oz</option>
                <option value="BOB_GRAM">BOB/g</option>
                <option value="PCT">%</option>
                <option value="COUNT">Conteo</option>
              </select>
              <input
                type="number"
                step="0.01"
                required
                value={threshold}
                onChange={(e) => setThreshold(e.target.value)}
                placeholder="Umbral"
                className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-sm text-white"
              />
              <input
                type="number"
                step="0.01"
                required
                value={hysteresis}
                onChange={(e) => setHysteresis(e.target.value)}
                placeholder="Histéresis"
                className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-sm text-white"
              />
              <button
                type="submit"
                className="rounded-lg bg-amber-500 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-amber-400"
              >
                Crear Regla
              </button>
            </div>
          </form>
        )}

        <div className="grid gap-6 lg:grid-cols-2">
          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
            <h2 className="mb-3 text-sm font-semibold text-slate-200">
              Reglas Configuradas ({rules.length})
            </h2>
            <div className="space-y-2">
              {rules.map((r) => (
                <div
                  key={r.id}
                  className="flex items-center justify-between rounded-lg border border-slate-800 bg-slate-950/60 p-3 text-xs"
                >
                  <div>
                    <p className="font-semibold text-white">{r.name}</p>
                    <p className="text-slate-400">
                      {r.rule_type} · Umbral {r.threshold_value} ({r.metric_unit}) · Estado{" "}
                      <span className="font-mono text-amber-300">{r.trigger_state}</span>
                    </p>
                  </div>
                  {canWrite && token && (
                    <button
                      type="button"
                      onClick={() =>
                        void alertService.toggleRule(token, r.id, !r.is_enabled).then(load)
                      }
                      className={`rounded px-2.5 py-1 font-medium ${
                        r.is_enabled
                          ? "bg-emerald-500/20 text-emerald-300"
                          : "bg-slate-800 text-slate-400"
                      }`}
                    >
                      {r.is_enabled ? "Activa" : "Pausada"}
                    </button>
                  )}
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
            <h2 className="mb-3 text-sm font-semibold text-slate-200">
              Bandeja de Eventos ({events.filter((e) => !e.is_read).length} sin leer)
            </h2>
            <div className="space-y-2">
              {events.map((ev) => (
                <div
                  key={ev.id}
                  className={`flex items-start justify-between gap-3 rounded-lg border p-3 text-xs ${
                    ev.is_read
                      ? "border-slate-800 bg-slate-950/40 text-slate-400"
                      : "border-amber-500/40 bg-amber-500/10 text-slate-100"
                  }`}
                >
                  <div>
                    <p>{ev.message}</p>
                    <p className="mt-1 text-[11px] text-slate-400">
                      {new Date(ev.triggered_at_utc).toLocaleString("es-BO")}
                    </p>
                  </div>
                  {!ev.is_read && (
                    <button
                      type="button"
                      onClick={() => void handleMarkRead(ev.id)}
                      className="inline-flex shrink-0 items-center gap-1 rounded bg-slate-800 px-2 py-1 text-[11px] text-amber-300 hover:bg-slate-700"
                    >
                      <Check className="h-3 w-3" />
                      Leída
                    </button>
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </Layout>
  );
}
