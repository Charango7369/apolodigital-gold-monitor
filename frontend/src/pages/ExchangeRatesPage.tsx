import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Layout } from "../components/Layout";
import { useAuth } from "../context/AuthContext";
import { ApiError } from "../services/http";
import { pricingService } from "../services/pricingService";
import type {
  ExchangeRateMode,
  OfficialExchangeRate,
  TenantExchangeRatesOverview,
} from "../types/api";

export function ExchangeRatesPage() {
  const { token, activeRole } = useAuth();
  const canEdit = activeRole === "OWNER" || activeRole === "ADMIN";

  const [official, setOfficial] = useState<OfficialExchangeRate | null>(null);
  const [overview, setOverview] = useState<TenantExchangeRatesOverview | null>(null);
  const [mode, setMode] = useState<ExchangeRateMode>("OFFICIAL_BCB");
  const [activeRateId, setActiveRateId] = useState<string>("");
  const [rateType, setRateType] = useState<"CUSTOM_COMPANY" | "MANUAL_TENANT" | "REFERENTIAL">(
    "CUSTOM_COMPANY",
  );
  const [label, setLabel] = useState("");
  const [rateValue, setRateValue] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!token) return;
    try {
      const [off, ov] = await Promise.all([
        pricingService.getOfficialExchangeRate(token).catch(() => null),
        pricingService.getExchangeRatesOverview(token),
      ]);
      setOfficial(off);
      setOverview(ov);
      setMode(ov.default_exchange_rate_mode);
      setActiveRateId(ov.active_tenant_exchange_rate_id ?? "");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Error cargando tipos de cambio");
    }
  }, [token]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleCreateRate = async (e: FormEvent) => {
    e.preventDefault();
    if (!token) return;
    setError(null);
    setMessage(null);
    try {
      await pricingService.createTenantExchangeRate(token, {
        rate_type: rateType,
        label,
        rate_bob_per_usd: rateValue,
        activate: true,
      });
      setLabel("");
      setRateValue("");
      setMessage("Tipo de cambio privado registrado.");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo guardar el tipo de cambio");
    }
  };

  const handleSaveSettings = async (e: FormEvent) => {
    e.preventDefault();
    if (!token || !overview) return;
    setError(null);
    setMessage(null);
    try {
      await pricingService.updatePricingSettings(token, {
        default_exchange_rate_mode: mode,
        active_tenant_exchange_rate_id: mode === "OFFICIAL_BCB" ? null : activeRateId || null,
        default_margin_buy_pct: overview.default_margin_buy_pct,
        default_margin_sell_pct: overview.default_margin_sell_pct,
        display_decimals_bob: overview.display_decimals_bob,
      });
      setMessage("Configuración comercial actualizada.");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo actualizar la configuración");
    }
  };

  return (
    <Layout>
      <div className="space-y-6">
        <h1 className="text-2xl font-bold text-white">Tipos de Cambio y Preferencias</h1>

        {message && (
          <div className="rounded-lg border border-emerald-500/40 bg-emerald-500/10 p-3 text-xs text-emerald-300">
            {message}
          </div>
        )}
        {error && (
          <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-300">
            {error}
          </div>
        )}

        <div className="grid gap-6 md:grid-cols-2">
          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <h2 className="text-sm font-semibold text-slate-200">
              Tipo de Cambio Oficial (Banco Central de Bolivia)
            </h2>
            {official ? (
              <div className="mt-3 space-y-1 text-sm">
                <p className="font-mono text-2xl font-bold text-amber-300">
                  Bs {official.official_rate} / USD
                </p>
                <p className="text-xs text-slate-400">
                  Vigencia: {official.effective_date} · Fuente: {official.ingestion_method}
                  {official.table_number ? ` (Tabla ${official.table_number})` : ""}
                </p>
              </div>
            ) : (
              <p className="mt-2 text-xs text-slate-400">Aún no sincronizado.</p>
            )}
          </div>

          <form
            onSubmit={(e) => void handleSaveSettings(e)}
            className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 space-y-3"
          >
            <h2 className="text-sm font-semibold text-slate-200">Modo Activo de Empresa</h2>
            <select
              disabled={!canEdit}
              value={mode}
              onChange={(e) => setMode(e.target.value as ExchangeRateMode)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            >
              <option value="OFFICIAL_BCB">Oficial BCB</option>
              <option value="CUSTOM_COMPANY">Personalizado de Empresa</option>
              <option value="MANUAL_TENANT">Manual de Empresa</option>
              <option value="REFERENTIAL">Referencial</option>
            </select>
            {mode !== "OFFICIAL_BCB" && overview && (
              <select
                disabled={!canEdit}
                value={activeRateId}
                onChange={(e) => setActiveRateId(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              >
                <option value="">-- Última tasa activa del tipo --</option>
                {overview.rates
                  .filter((r) => r.rate_type === mode)
                  .map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.label} (Bs {r.rate_bob_per_usd})
                    </option>
                  ))}
              </select>
            )}
            {canEdit && (
              <button
                type="submit"
                className="rounded-lg bg-amber-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-amber-400"
              >
                Guardar Preferencia
              </button>
            )}
          </form>
        </div>

        {canEdit && (
          <form
            onSubmit={(e) => void handleCreateRate(e)}
            className="rounded-xl border border-slate-800 bg-slate-900/70 p-5"
          >
            <h2 className="mb-3 text-sm font-semibold text-slate-200">
              Registrar Nueva Tasa Privada de Empresa
            </h2>
            <div className="grid gap-3 md:grid-cols-4">
              <select
                value={rateType}
                onChange={(e) =>
                  setRateType(
                    e.target.value as "CUSTOM_COMPANY" | "MANUAL_TENANT" | "REFERENTIAL",
                  )
                }
                className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              >
                <option value="CUSTOM_COMPANY">Personalizado</option>
                <option value="MANUAL_TENANT">Manual</option>
                <option value="REFERENTIAL">Referencial</option>
              </select>
              <input
                type="text"
                required
                placeholder="Etiqueta (ej. Mesa La Paz)"
                value={label}
                onChange={(e) => setLabel(e.target.value)}
                className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              />
              <input
                type="number"
                step="0.0001"
                required
                placeholder="Bs/USD (ej. 13.50)"
                value={rateValue}
                onChange={(e) => setRateValue(e.target.value)}
                className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-sm text-white"
              />
              <button
                type="submit"
                className="rounded-lg bg-amber-500 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-amber-400"
              >
                Registrar Tasa
              </button>
            </div>
          </form>
        )}

        {overview && (
          <div className="overflow-hidden rounded-xl border border-slate-800 bg-slate-900/70">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-900 text-xs uppercase text-slate-400">
                <tr>
                  <th className="px-4 py-2.5">Tipo</th>
                  <th className="px-4 py-2.5">Etiqueta</th>
                  <th className="px-4 py-2.5">Valor (Bs/USD)</th>
                  <th className="px-4 py-2.5">Estado</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {overview.rates.map((r) => (
                  <tr key={r.id}>
                    <td className="px-4 py-2.5 font-mono text-xs text-slate-300">{r.rate_type}</td>
                    <td className="px-4 py-2.5 text-white">{r.label}</td>
                    <td className="px-4 py-2.5 font-mono text-amber-300">{r.rate_bob_per_usd}</td>
                    <td className="px-4 py-2.5 text-xs">
                      {r.is_active ? (
                        <span className="text-emerald-400">Activa</span>
                      ) : (
                        <span className="text-slate-500">Histórica</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </Layout>
  );
}
