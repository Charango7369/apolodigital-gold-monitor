import { useCallback, useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import { GoldPriceChart } from "../charts/GoldPriceChart";
import { FreshnessBadge } from "../components/FreshnessBadge";
import { KaratTable } from "../components/KaratTable";
import { Layout } from "../components/Layout";
import { useAuth } from "../context/AuthContext";
import { ApiError } from "../services/http";
import { pricingService } from "../services/pricingService";
import type { CurrentPricingResponse, PricingHistoryResponse } from "../types/api";

export function DashboardPage() {
  const { token, user } = useAuth();
  const [pricing, setPricing] = useState<CurrentPricingResponse | null>(null);
  const [history, setHistory] = useState<PricingHistoryResponse | null>(null);
  const [measuredPurity, setMeasuredPurity] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    if (!token || !user?.active_tenant_id) return;
    setLoading(true);
    setError(null);
    try {
      const purityParam =
        measuredPurity.trim() && Number(measuredPurity) > 0 && Number(measuredPurity) <= 1
          ? measuredPurity.trim()
          : undefined;
      const [cur, hist] = await Promise.all([
        pricingService.getCurrentPricing(token, { measuredPurity: purityParam }),
        pricingService.getHistory(token, { limit: 96 }),
      ]);
      setPricing(cur);
      setHistory(hist);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Error cargando datos del panel");
    } finally {
      setLoading(false);
    }
  }, [token, user?.active_tenant_id, measuredPurity]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  return (
    <Layout>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-bold text-white">Panel de Cotización de Oro</h1>
            <p className="text-xs text-slate-400">
              Referencia informativa XAU/USD → BOB (no ejecuta operaciones financieras)
            </p>
          </div>
          <div className="flex items-center gap-3">
            {pricing && (
              <FreshnessBadge status={pricing.freshness_status} ageSeconds={pricing.age_seconds} />
            )}
            <button
              type="button"
              onClick={() => void loadData()}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-800"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Actualizar
            </button>
          </div>
        </div>

        {loading && (
          <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-8 text-center text-sm text-slate-400">
            Cargando cotización e histórico...
          </div>
        )}

        {error && (
          <div
            role="alert"
            className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-4 text-sm text-rose-300"
          >
            {error}
          </div>
        )}

        {!loading && pricing && (
          <>
            {pricing.is_stale && (
              <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-xs text-rose-200">
                Advertencia: la última cotización válida supera el umbral de frescura configurado.
                Verifique la disponibilidad del proveedor antes de tomar decisiones comerciales.
              </div>
            )}

            <div className="grid gap-4 md:grid-cols-4">
              <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
                <p className="text-xs text-slate-400">Spot Internacional (XAU/USD)</p>
                <p className="mt-1 font-mono text-2xl font-bold text-white">
                  ${pricing.price_oz_usd}
                </p>
                <p className="mt-1 text-xs text-slate-400">
                  USD/g 24K: <span className="font-mono text-slate-200">${pricing.gram_usd}</span>
                </p>
              </div>

              <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-4">
                <p className="text-xs text-amber-200">Gramo Oro 24K (BOB)</p>
                <p className="mt-1 font-mono text-2xl font-bold text-amber-300">
                  Bs {pricing.gram_bob_24k}
                </p>
                <p className="mt-1 text-xs text-amber-200/80">Onza troy = 31.1034768 g</p>
              </div>

              <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
                <p className="text-xs text-slate-400">Tipo de Cambio Aplicado</p>
                <p className="mt-1 font-mono text-2xl font-bold text-white">
                  Bs {pricing.exchange_rate.rate_bob_per_usd}
                </p>
                <p className="mt-1 text-xs text-slate-300">{pricing.exchange_rate.source_label}</p>
              </div>

              <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
                <p className="text-xs text-slate-400">Estadísticas del Período</p>
                {history ? (
                  <div className="mt-1 space-y-1 text-xs">
                    <p className="text-slate-300">
                      Mín / Máx (BOB/g):{" "}
                      <span className="font-mono text-white">
                        {history.statistics.min_gram_bob_24k} – {history.statistics.max_gram_bob_24k}
                      </span>
                    </p>
                    <p className="text-slate-300">
                      Promedio:{" "}
                      <span className="font-mono text-amber-300">
                        Bs {history.statistics.avg_gram_bob_24k}
                      </span>
                    </p>
                    <p className="text-slate-400">Muestras: {history.statistics.sample_count}</p>
                  </div>
                ) : (
                  <p className="mt-2 text-xs text-slate-500">Sin datos históricos</p>
                )}
              </div>
            </div>

            <div className="grid gap-6 lg:grid-cols-3">
              <div className="lg:col-span-2">
                {history && <GoldPriceChart points={history.points} />}
              </div>
              <div className="space-y-4">
                <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
                  <label
                    htmlFor="measured-purity"
                    className="block text-xs font-medium text-slate-300"
                  >
                    Pureza medida opcional (ej. 0.8950)
                  </label>
                  <input
                    id="measured-purity"
                    type="text"
                    value={measuredPurity}
                    onChange={(e) => setMeasuredPurity(e.target.value)}
                    placeholder="0.8950"
                    className="mt-1.5 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 font-mono text-sm text-white focus:border-amber-500 focus:outline-none"
                  />
                </div>
                <KaratTable items={pricing.karat_breakdown} />
              </div>
            </div>
          </>
        )}
      </div>
    </Layout>
  );
}
