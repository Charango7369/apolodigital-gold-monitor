import { useCallback, useEffect, useState, type FormEvent } from "react";
import { AlertTriangle, Bell, Check, ChevronDown, Plus, ShieldAlert } from "lucide-react";
import { Layout } from "../components/Layout";
import { useAuth } from "../context/AuthContext";
import { useSunlightMode } from "../context/ThemeContext";
import { alertService } from "../services/alertService";
import { ApiError } from "../services/http";
import type { AlertEvent, AlertRule, AlertRuleType } from "../types/api";

export function AlertsPage() {
  const { token, activeRole } = useAuth();
  const { sunlight } = useSunlightMode();
  const canWrite = activeRole === "OWNER" || activeRole === "ADMIN" || activeRole === "ANALYST";

  const [rules, setRules] = useState<AlertRule[]>([]);
  const [events, setEvents] = useState<AlertEvent[]>([]);
  const [showCreate, setShowCreate] = useState(false);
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
        threshold_value: threshold.replace(",", "."),
        hysteresis_value: hysteresis.replace(",", "."),
        cooldown_minutes: 60,
      });
      setName("");
      setShowCreate(false);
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

  const unreadCount = events.filter((e) => !e.is_read).length;
  const ruleTypeById = new Map(rules.map((r) => [r.id, r.rule_type]));

  const cardClass = sunlight
    ? "rounded-2xl border-2 border-slate-300 bg-white p-4 shadow-sm"
    : "rounded-2xl border border-blue-500/25 bg-[#0d2347] p-4";

  const inputClass = sunlight
    ? "min-h-[48px] w-full rounded-xl border-2 border-slate-400 bg-white px-3.5 text-base text-[#0a1628]"
    : "min-h-[48px] w-full rounded-xl border border-blue-400/30 bg-[#0a1628] px-3.5 text-base text-white";

  return (
    <Layout>
      <div className="space-y-4">
        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <Bell className="h-6 w-6 text-[#f0b429]" />
            <div>
              <h1 className="font-display text-xl font-extrabold md:text-2xl">
                Alertas ({unreadCount} nuevas)
              </h1>
              <p className="text-xs" style={{ color: "var(--apolo-text-muted)" }}>
                Avisos de precio y estado del proveedor
              </p>
            </div>
          </div>

          {canWrite && (
            <button
              type="button"
              onClick={() => setShowCreate((v) => !v)}
              className="inline-flex min-h-[48px] items-center gap-1.5 rounded-xl bg-[#1a4fd6] px-3.5 text-xs font-bold text-white transition hover:bg-[#3b82f6]"
            >
              <Plus className="h-4 w-4" />
              <span>Nueva Regla</span>
              <ChevronDown
                className={`h-4 w-4 transition ${showCreate ? "rotate-180" : ""}`}
              />
            </button>
          )}
        </div>

        {error && (
          <div
            role="alert"
            className="rounded-2xl border-2 border-rose-500/60 bg-rose-500/15 p-3.5 text-sm font-semibold text-rose-400"
          >
            {error}
          </div>
        )}

        {canWrite && showCreate && (
          <form onSubmit={(e) => void handleCreate(e)} className={`${cardClass} space-y-3`}>
            <h2 className="font-display text-sm font-bold uppercase tracking-wide">
              Crear Regla de Alerta
            </h2>
            <div className="grid gap-3 md:grid-cols-2">
              <input
                type="text"
                required
                placeholder="Nombre (ej. Techo 3800 USD)"
                value={name}
                onChange={(e) => setName(e.target.value)}
                className={inputClass}
              />
              <select
                value={ruleType}
                onChange={(e) => setRuleType(e.target.value as AlertRuleType)}
                className={inputClass}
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
                className={inputClass}
              >
                <option value="USD_OZ">USD/oz</option>
                <option value="BOB_GRAM">BOB/g</option>
                <option value="PCT">%</option>
                <option value="COUNT">Conteo</option>
              </select>
              <div className="grid grid-cols-2 gap-2">
                <input
                  type="text"
                  inputMode="decimal"
                  required
                  value={threshold}
                  onChange={(e) => setThreshold(e.target.value)}
                  placeholder="Umbral"
                  className={`${inputClass} font-mono font-bold`}
                />
                <input
                  type="text"
                  inputMode="decimal"
                  required
                  value={hysteresis}
                  onChange={(e) => setHysteresis(e.target.value)}
                  placeholder="Histéresis"
                  className={`${inputClass} font-mono font-bold`}
                />
              </div>
            </div>
            <button
              type="submit"
              className="min-h-[52px] w-full rounded-xl bg-[#f0b429] px-4 text-base font-extrabold text-[#0a1628] transition hover:bg-[#fbbf24]"
            >
              Guardar Regla
            </button>
          </form>
        )}

        <div className="grid gap-5 lg:grid-cols-2">
          {/* Bandeja de Eventos por Prioridad Visual */}
          <section className="space-y-3">
            <h2 className="font-display text-sm font-bold uppercase tracking-wide opacity-85">
              Eventos Recientes ({events.length})
            </h2>

            {events.length === 0 ? (
              <div className={`${cardClass} p-6 text-center text-sm`} style={{ color: "var(--apolo-text-muted)" }}>
                Sin eventos de alerta registrados.
              </div>
            ) : (
              events.map((ev) => {
                const ruleTypeForEvent = ruleTypeById.get(ev.rule_id);
                const isCritical =
                  ruleTypeForEvent === "STALE_DATA" || ruleTypeForEvent === "FETCH_FAILURE";
                const Icon = isCritical ? ShieldAlert : AlertTriangle;

                return (
                  <article
                    key={ev.id}
                    className={`rounded-2xl border-l-4 p-4 ${
                      isCritical
                        ? sunlight
                          ? "border-2 border-l-8 border-rose-700 bg-rose-50 text-[#0a1628]"
                          : "border-rose-500 bg-rose-500/15 text-white"
                        : sunlight
                          ? "border-2 border-l-8 border-amber-700 bg-amber-50 text-[#0a1628]"
                          : "border-[#f0b429] bg-[#0d2347] text-white"
                    } ${ev.is_read ? "opacity-65" : ""}`}
                  >
                    <div className="flex items-start gap-3">
                      <Icon
                        className={`mt-0.5 h-5 w-5 shrink-0 ${
                          isCritical ? "text-rose-500" : "text-[#f0b429]"
                        }`}
                      />
                      <div className="min-w-0 flex-1">
                        <span
                          className={`inline-block rounded px-2 py-0.5 text-[10px] font-extrabold uppercase ${
                            isCritical
                              ? "bg-rose-500/20 text-rose-400"
                              : "bg-amber-500/20 text-[#f0b429]"
                          }`}
                        >
                          {isCritical ? "Crítica" : "Alerta de Precio"}
                        </span>
                        <p className="mt-1 text-sm font-bold">{ev.message}</p>
                        <p className="mt-1 text-xs" style={{ color: "var(--apolo-text-muted)" }}>
                          {new Date(ev.triggered_at_utc).toLocaleString("es-BO")}
                        </p>
                      </div>
                    </div>

                    {!ev.is_read && (
                      <button
                        type="button"
                        onClick={() => void handleMarkRead(ev.id)}
                        className="mt-3 flex min-h-[48px] w-full items-center justify-center gap-2 rounded-xl bg-[#1a4fd6] text-sm font-bold text-white transition hover:bg-[#3b82f6]"
                      >
                        <Check className="h-4 w-4" />
                        Marcar como leída
                      </button>
                    )}
                  </article>
                );
              })
            )}
          </section>

          {/* Reglas Configuradas */}
          <section className="space-y-3">
            <h2 className="font-display text-sm font-bold uppercase tracking-wide opacity-85">
              Reglas Configuradas ({rules.length})
            </h2>

            {rules.map((r) => (
              <div
                key={r.id}
                className={`${cardClass} flex items-center justify-between gap-3`}
              >
                <div className="min-w-0">
                  <p className="truncate text-sm font-bold">{r.name}</p>
                  <p className="mt-0.5 text-xs" style={{ color: "var(--apolo-text-muted)" }}>
                    {r.rule_type} · Umbral {r.threshold_value} ({r.metric_unit})
                  </p>
                </div>

                {canWrite && token && (
                  <button
                    type="button"
                    onClick={() =>
                      void alertService.toggleRule(token, r.id, !r.is_enabled).then(load)
                    }
                    className={`min-h-[44px] shrink-0 rounded-xl px-3.5 text-xs font-extrabold transition ${
                      r.is_enabled
                        ? sunlight
                          ? "bg-emerald-100 text-emerald-900 border-2 border-emerald-700"
                          : "bg-emerald-500/20 text-emerald-300"
                        : sunlight
                          ? "bg-slate-200 text-slate-700"
                          : "bg-[#0a1628] text-slate-400"
                    }`}
                  >
                    {r.is_enabled ? "Activa" : "Pausada"}
                  </button>
                )}
              </div>
            ))}
          </section>
        </div>
      </div>
    </Layout>
  );
}
