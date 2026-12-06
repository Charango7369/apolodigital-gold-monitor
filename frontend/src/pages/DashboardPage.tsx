import { lazy, Suspense, useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowDownLeft, ArrowUpRight, BarChart3, ChevronDown, RefreshCw } from "lucide-react";
import { FreshnessBadge } from "../components/FreshnessBadge";
import { KaratTable } from "../components/KaratTable";
import { Layout } from "../components/Layout";
import { useAuth } from "../context/AuthContext";
import { useSunlightMode } from "../context/ThemeContext";
import { ApiError } from "../services/http";
import { pricingService } from "../services/pricingService";
import type { CurrentPricingResponse, PricingHistoryResponse } from "../types/api";

const GoldPriceChart = lazy(() =>
  import("../charts/GoldPriceChart").then((m) => ({ default: m.GoldPriceChart })),
);

function readCachedPricing(tenantId: string | null | undefined): CurrentPricingResponse | null {
  if (!tenantId) return null;
  try {
    const raw = localStorage.getItem(`apolo_last_pricing_${tenantId}`);
    return raw ? (JSON.parse(raw) as CurrentPricingResponse) : null;
  } catch {
    return null;
  }
}

export function DashboardPage() {
  const { token, user, activeMembership } = useAuth();
  const { sunlight } = useSunlightMode();
  const navigate = useNavigate();

  const [pricing, setPricing] = useState<CurrentPricingResponse | null>(() =>
    readCachedPricing(user?.active_tenant_id),
  );
  const [history, setHistory] = useState<PricingHistoryResponse | null>(null);
  const [measuredPurity, setMeasuredPurity] = useState("");
  const [showChartMobile, setShowChartMobile] = useState(false);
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
      if (!purityParam) {
        try {
          localStorage.setItem(`apolo_last_pricing_${user.active_tenant_id}`, JSON.stringify(cur));
        } catch {
          // Ignorar errores de cuota de almacenamiento
        }
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Error cargando datos del panel");
    } finally {
      setLoading(false);
    }
  }, [token, user?.active_tenant_id, measuredPurity]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const cardClass = sunlight
    ? "rounded-2xl border-2 border-slate-300 bg-white p-4 shadow-sm"
    : "rounded-2xl border border-blue-500/25 bg-[#0d2347] p-4";

  const heroClass = sunlight
    ? "rounded-2xl border-2 border-amber-700 bg-amber-50 p-5 shadow-sm"
    : "rounded-2xl border border-[#f0b429]/50 bg-gradient-to-br from-[#0d2347] to-[#1a4fd6]/30 p-5 shadow-lg";

  return (
    <Layout>
      <div className="space-y-4 md:space-y-6">
        {loading && !pricing && (
          <div className={`${cardClass} p-8 text-center text-sm`} style={{ color: "var(--apolo-text-muted)" }}>
            Cargando cotización actual...
          </div>
        )}

        {error && (
          <div
            role="alert"
            className="rounded-2xl border-2 border-rose-500/60 bg-rose-500/15 p-4 text-sm font-semibold text-rose-400"
          >
            {error}
          </div>
        )}

        {pricing && (
          <>
            {pricing.is_stale && (
              <div
                role="alert"
                className={`rounded-2xl border-2 px-4 py-3 text-sm font-semibold ${
                  sunlight
                    ? "border-rose-700 bg-rose-100 text-rose-900"
                    : "border-rose-500/50 bg-rose-500/15 text-rose-200"
                }`}
              >
                Advertencia: la última cotización supera el umbral de frescura. Verifica antes de operar.
              </div>
            )}

            {/* 1. Hero Precio del Oro 24K */}
            <section className={heroClass}>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span
                  className="text-xs font-extrabold uppercase tracking-wider"
                  style={{ color: "var(--apolo-gold-text)" }}
                >
                  Oro 24K · {activeMembership?.city_focus ?? "Bolivia"}
                </span>
                <FreshnessBadge status={pricing.freshness_status} ageSeconds={pricing.age_seconds} />
              </div>

              <p className="mt-2 font-mono text-4xl font-extrabold tabular-nums tracking-tight md:text-5xl">
                Bs {pricing.gram_bob_24k}
                <span className="ml-1.5 text-base font-semibold opacity-75">/g</span>
              </p>

              <p className="mt-2 text-sm font-medium" style={{ color: "var(--apolo-text-secondary)" }}>
                Spot XAU/USD: <span className="font-mono font-bold">${pricing.price_oz_usd}</span>/oz ·{" "}
                <span className="font-mono">${pricing.gram_usd}</span>/g
              </p>
            </section>

            {/* 2. Tipo de Cambio + Botón Actualizar (48x48px) */}
            <section className={`${cardClass} flex items-center justify-between gap-3`}>
              <div>
                <p
                  className="text-xs font-bold uppercase tracking-wide"
                  style={{ color: "var(--apolo-text-muted)" }}
                >
                  Tipo de Cambio Aplicado
                </p>
                <p className="mt-0.5 font-mono text-2xl font-extrabold tabular-nums">
                  Bs {pricing.exchange_rate.rate_bob_per_usd}
                </p>
                <p className="text-xs font-medium" style={{ color: "var(--apolo-text-secondary)" }}>
                  {pricing.exchange_rate.source_label}
                </p>
              </div>
              <button
                type="button"
                onClick={() => void loadData()}
                aria-label="Actualizar cotización"
                className={`inline-flex min-h-[48px] min-w-[48px] items-center justify-center gap-2 rounded-xl px-3.5 text-sm font-bold transition active:scale-[0.97] ${
                  sunlight
                    ? "border-2 border-[#0a1628] bg-slate-100 text-[#0a1628]"
                    : "border border-blue-400/30 bg-[#1a4fd6]/30 text-white hover:bg-[#1a4fd6]/50"
                }`}
              >
                <RefreshCw className="h-5 w-5" />
                <span className="hidden sm:inline">Actualizar</span>
              </button>
            </section>

            {/* 3. Acciones Rápidas de Campo (1 toque) */}
            <section className="grid grid-cols-2 gap-3">
              <button
                type="button"
                onClick={() => navigate("/simulate?side=BUY")}
                className="flex min-h-[56px] items-center justify-center gap-2 rounded-2xl bg-[#1a4fd6] px-4 text-base font-bold text-white shadow-md transition hover:bg-[#3b82f6] active:scale-[0.98]"
              >
                <ArrowDownLeft className="h-5 w-5 shrink-0" />
                <span>Simular Compra</span>
              </button>
              <button
                type="button"
                onClick={() => navigate("/simulate?side=SELL")}
                className={`flex min-h-[56px] items-center justify-center gap-2 rounded-2xl px-4 text-base font-bold transition active:scale-[0.98] ${
                  sunlight
                    ? "border-2 border-[#0a1628] bg-[#f0b429] text-[#0a1628]"
                    : "bg-[#f0b429] text-[#0a1628] hover:bg-[#fbbf24]"
                }`}
              >
                <ArrowUpRight className="h-5 w-5 shrink-0" />
                <span>Simular Venta</span>
              </button>
            </section>

            {/* 4. Referencia por Quilataje + Pureza Medida Opcional */}
            <div className="grid gap-4 lg:grid-cols-3">
              <div className="space-y-3 lg:col-span-1">
                <KaratTable items={pricing.karat_breakdown} />

                <div className={cardClass}>
                  <label
                    htmlFor="measured-purity"
                    className="block text-xs font-bold uppercase tracking-wide"
                    style={{ color: "var(--apolo-text-muted)" }}
                  >
                    Pureza medida opcional (ej. 0.8950)
                  </label>
                  <input
                    id="measured-purity"
                    type="text"
                    inputMode="decimal"
                    value={measuredPurity}
                    onChange={(e) => setMeasuredPurity(e.target.value)}
                    placeholder="0.8950"
                    className={`mt-2 min-h-[48px] w-full rounded-xl border px-3.5 font-mono text-base font-semibold focus:outline-none ${
                      sunlight
                        ? "border-2 border-slate-400 bg-white text-[#0a1628]"
                        : "border-blue-400/30 bg-[#0a1628] text-white focus:border-[#f0b429]"
                    }`}
                  />
                </div>
              </div>

              {/* 5. Gráfico y Estadísticas: Colapsable en móvil, visible en desktop */}
              <div className="space-y-3 lg:col-span-2">
                <button
                  type="button"
                  onClick={() => setShowChartMobile((v) => !v)}
                  className={`${cardClass} flex min-h-[52px] w-full items-center justify-between text-left font-bold md:hidden`}
                >
                  <span className="flex items-center gap-2 text-sm">
                    <BarChart3 className="h-5 w-5 text-[#f0b429]" />
                    Ver gráfico histórico y estadísticas
                  </span>
                  <ChevronDown
                    className={`h-5 w-5 transition ${showChartMobile ? "rotate-180" : ""}`}
                  />
                </button>

                <div className={`${showChartMobile ? "block" : "hidden"} md:block space-y-4`}>
                  {history && (
                    <>
                      <Suspense
                        fallback={
                          <div className={`${cardClass} p-6 text-center text-xs`} style={{ color: "var(--apolo-text-muted)" }}>
                            Cargando gráfico...
                          </div>
                        }
                      >
                        <GoldPriceChart points={history.points} />
                      </Suspense>
                      <div className={`${cardClass} grid grid-cols-3 gap-3 text-center`}>
                        <div>
                          <p className="text-[11px] font-semibold uppercase" style={{ color: "var(--apolo-text-muted)" }}>
                            Mínimo
                          </p>
                          <p className="mt-0.5 font-mono text-sm font-bold tabular-nums">
                            Bs {history.statistics.min_gram_bob_24k}
                          </p>
                        </div>
                        <div>
                          <p className="text-[11px] font-semibold uppercase" style={{ color: "var(--apolo-text-muted)" }}>
                            Promedio
                          </p>
                          <p
                            className="mt-0.5 font-mono text-sm font-bold tabular-nums"
                            style={{ color: "var(--apolo-gold-text)" }}
                          >
                            Bs {history.statistics.avg_gram_bob_24k}
                          </p>
                        </div>
                        <div>
                          <p className="text-[11px] font-semibold uppercase" style={{ color: "var(--apolo-text-muted)" }}>
                            Máximo
                          </p>
                          <p className="mt-0.5 font-mono text-sm font-bold tabular-nums">
                            Bs {history.statistics.max_gram_bob_24k}
                          </p>
                        </div>
                      </div>
                    </>
                  )}
                </div>
              </div>
            </div>
          </>
        )}
      </div>
    </Layout>
  );
}
