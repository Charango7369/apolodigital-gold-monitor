import { useCallback, useEffect, useState, type FormEvent } from "react";
import { SlidersHorizontal } from "lucide-react";
import { Layout } from "../components/Layout";
import { useAuth } from "../context/AuthContext";
import { useSunlightMode } from "../context/ThemeContext";
import { ApiError } from "../services/http";
import { pricingService } from "../services/pricingService";
import type {
  ExchangeRateMode,
  OfficialExchangeRate,
  TenantExchangeRatesOverview,
} from "../types/api";

export function ExchangeRatesPage() {
  const { token, activeRole } = useAuth();
  const { sunlight } = useSunlightMode();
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
        rate_bob_per_usd: rateValue.replace(",", "."),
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

  const cardClass = sunlight
    ? "rounded-2xl border-2 border-slate-300 bg-white p-4 shadow-sm"
    : "rounded-2xl border border-blue-500/25 bg-[#0d2347] p-4";

  const inputClass = sunlight
    ? "min-h-[52px] w-full rounded-xl border-2 border-slate-400 bg-white px-3.5 text-base text-[#0a1628]"
    : "min-h-[52px] w-full rounded-xl border border-blue-400/30 bg-[#0a1628] px-3.5 text-base text-white";

  return (
    <Layout>
      <div className="space-y-4">
        <div className="flex items-center gap-2.5">
          <SlidersHorizontal className="h-6 w-6 text-[#f0b429]" />
          <h1 className="font-display text-xl font-extrabold md:text-2xl">
            Tipos de Cambio y Preferencias
          </h1>
        </div>

        {message && (
          <div className="rounded-2xl border-2 border-emerald-500/50 bg-emerald-500/15 p-3.5 text-sm font-semibold text-emerald-400">
            {message}
          </div>
        )}
        {error && (
          <div
            role="alert"
            className="rounded-2xl border-2 border-rose-500/60 bg-rose-500/15 p-3.5 text-sm font-semibold text-rose-400"
          >
            {error}
          </div>
        )}

        <div className="grid gap-4 md:grid-cols-2">
          <div className={cardClass}>
            <h2
              className="text-xs font-bold uppercase tracking-wide"
              style={{ color: "var(--apolo-text-muted)" }}
            >
              Oficial BCB
            </h2>
            {official ? (
              <div className="mt-2 space-y-1">
                <p
                  className="font-mono text-3xl font-extrabold tabular-nums"
                  style={{ color: "var(--apolo-gold-text)" }}
                >
                  Bs {official.official_rate} <span className="text-sm font-medium">/ USD</span>
                </p>
                <p className="text-xs" style={{ color: "var(--apolo-text-secondary)" }}>
                  Vigencia: {official.effective_date} · Fuente: {official.ingestion_method}
                  {official.table_number ? ` (Tabla ${official.table_number})` : ""}
                </p>
              </div>
            ) : (
              <p className="mt-2 text-sm" style={{ color: "var(--apolo-text-muted)" }}>
                Aún no sincronizado.
              </p>
            )}
          </div>

          <form onSubmit={(e) => void handleSaveSettings(e)} className={`${cardClass} space-y-3`}>
            <h2
              className="text-xs font-bold uppercase tracking-wide"
              style={{ color: "var(--apolo-text-muted)" }}
            >
              Modo Activo de Empresa
            </h2>
            <select
              disabled={!canEdit}
              value={mode}
              onChange={(e) => setMode(e.target.value as ExchangeRateMode)}
              className={inputClass}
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
                className={inputClass}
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
                className="min-h-[52px] w-full rounded-xl bg-[#f0b429] px-4 text-base font-extrabold text-[#0a1628] transition hover:bg-[#fbbf24]"
              >
                Guardar Preferencia
              </button>
            )}
          </form>
        </div>

        {canEdit && (
          <form onSubmit={(e) => void handleCreateRate(e)} className={`${cardClass} space-y-3`}>
            <h2 className="font-display text-sm font-bold uppercase tracking-wide">
              Registrar Nueva Tasa Privada
            </h2>
            <div className="grid gap-3 md:grid-cols-4">
              <select
                value={rateType}
                onChange={(e) =>
                  setRateType(
                    e.target.value as "CUSTOM_COMPANY" | "MANUAL_TENANT" | "REFERENTIAL",
                  )
                }
                className={inputClass}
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
                className={inputClass}
              />
              <input
                type="text"
                inputMode="decimal"
                required
                placeholder="Ej. 12.15"
                value={rateValue}
                onChange={(e) => setRateValue(e.target.value)}
                className={`${inputClass} font-mono font-bold`}
              />
              <button
                type="submit"
                className="min-h-[52px] rounded-xl bg-[#1a4fd6] px-4 text-base font-extrabold text-white transition hover:bg-[#3b82f6]"
              >
                Guardar y Activar
              </button>
            </div>
          </form>
        )}

        {overview && overview.rates.length > 0 && (
          <section className="space-y-3">
            <h2 className="font-display text-sm font-bold uppercase tracking-wide opacity-85">
              Tasas Privadas Registradas ({overview.rates.length})
            </h2>
            <div className="grid gap-3 md:grid-cols-2">
              {overview.rates.map((r) => (
                <div key={r.id} className={`${cardClass} flex items-center justify-between gap-3`}>
                  <div>
                    <p className="text-sm font-bold">{r.label}</p>
                    <p className="text-xs" style={{ color: "var(--apolo-text-muted)" }}>
                      {r.rate_type}
                    </p>
                  </div>
                  <p
                    className="font-mono text-xl font-extrabold tabular-nums"
                    style={{ color: "var(--apolo-gold-text)" }}
                  >
                    Bs {r.rate_bob_per_usd}
                  </p>
                </div>
              ))}
            </div>
          </section>
        )}
      </div>
    </Layout>
  );
}
