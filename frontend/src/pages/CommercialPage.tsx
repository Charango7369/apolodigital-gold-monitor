import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";
import { Calculator, ChevronDown, Download, Save } from "lucide-react";
import { Layout } from "../components/Layout";
import { useAuth } from "../context/AuthContext";
import { useSunlightMode } from "../context/ThemeContext";
import { commercialService } from "../services/commercialService";
import { ApiError } from "../services/http";
import type {
  CityContext,
  CommercialCalculationOut,
  KaratCode,
  OperationSide,
  SimulationOut,
} from "../types/api";

const KARATS: KaratCode[] = ["24K", "22K", "18K", "14K", "10K"];
const QUICK_WEIGHTS = ["1", "5", "10", "50"];

export function CommercialPage() {
  const [searchParams] = useSearchParams();
  const { token, activeRole, activeMembership } = useAuth();
  const { sunlight } = useSunlightMode();
  const canSave = activeRole === "OWNER" || activeRole === "ADMIN" || activeRole === "ANALYST";

  const focusUpper = (activeMembership?.city_focus ?? "").toUpperCase();
  const defaultCity: CityContext = focusUpper.includes("APOLO")
    ? "APOLO"
    : focusUpper.includes("MAPIRI")
      ? "MAPIRI"
      : focusUpper.includes("GUANAY")
        ? "GUANAY"
        : focusUpper.includes("TEOPONTE")
          ? "TEOPONTE"
          : "LA_PAZ";

  const [operationSide, setOperationSide] = useState<OperationSide>(
    searchParams.get("side") === "SELL" ? "SELL" : "BUY",
  );
  const [cityContext, setCityContext] = useState<CityContext>(
    (searchParams.get("city") as CityContext) || defaultCity,
  );
  const [weightGrams, setWeightGrams] = useState(searchParams.get("weight") ?? "10");
  const [karatCode, setKaratCode] = useState<KaratCode>(
    (searchParams.get("karat") as KaratCode) || "18K",
  );
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [measuredPurity, setMeasuredPurity] = useState(searchParams.get("purity") ?? "");
  const [marginPct, setMarginPct] = useState(searchParams.get("margin") ?? "2.0");
  const [notes, setNotes] = useState(searchParams.get("notes") ?? "");

  const [result, setResult] = useState<CommercialCalculationOut | null>(null);
  const [simulations, setSimulations] = useState<SimulationOut[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [savedFeedback, setSavedFeedback] = useState(false);
  const [busy, setBusy] = useState(false);

  const loadSimulations = useCallback(async () => {
    if (!token) return;
    try {
      const list = await commercialService.listSimulations(token);
      setSimulations(list);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Error cargando historial");
    }
  }, [token]);

  useEffect(() => {
    void loadSimulations();
  }, [loadSimulations]);

  const buildPayload = () => ({
    operation_side: operationSide,
    city_context: cityContext,
    weight_grams: weightGrams.replace(",", "."),
    karat_code: karatCode,
    measured_purity: measuredPurity.trim() ? measuredPurity.trim().replace(",", ".") : null,
    margin_pct: marginPct.trim() ? marginPct.trim().replace(",", ".") : null,
    notes: notes.trim() ? notes.trim() : null,
  });

  const handleCalculate = async (e: FormEvent) => {
    e.preventDefault();
    if (!token) return;
    setError(null);
    setSavedFeedback(false);
    setBusy(true);
    try {
      const calc = await commercialService.calculate(token, buildPayload());
      setResult(calc);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo calcular");
    } finally {
      setBusy(false);
    }
  };

  const handleSaveSimulation = async () => {
    if (!token) return;
    setError(null);
    setBusy(true);
    try {
      await commercialService.createSimulation(token, buildPayload());
      setNotes("");
      setSavedFeedback(true);
      await loadSimulations();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo guardar la simulación");
    } finally {
      setBusy(false);
    }
  };

  const handleExportCsv = async () => {
    if (!token) return;
    const blob = await commercialService.downloadCsv(token);
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "simulaciones_gold_monitor.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  const cardClass = sunlight
    ? "rounded-2xl border-2 border-slate-300 bg-white p-4 shadow-sm"
    : "rounded-2xl border border-blue-500/25 bg-[#0d2347] p-4";

  const inputClass = sunlight
    ? "min-h-[52px] w-full rounded-xl border-2 border-slate-400 bg-white px-4 font-mono text-lg font-bold text-[#0a1628] focus:border-[#1d4ed8] focus:outline-none"
    : "min-h-[52px] w-full rounded-xl border border-blue-400/30 bg-[#0a1628] px-4 font-mono text-lg font-bold text-white focus:border-[#f0b429] focus:outline-none";

  return (
    <Layout>
      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <Calculator className="h-6 w-6 text-[#f0b429]" />
            <div>
              <h1 className="font-display text-xl font-extrabold md:text-2xl">
                Simulador Comercial
              </h1>
              <p className="text-xs" style={{ color: "var(--apolo-text-muted)" }}>
                Asesoría La Paz y Apolo (no ejecuta transacciones)
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => void handleExportCsv()}
            className={`inline-flex min-h-[48px] items-center gap-2 rounded-xl border px-3.5 text-xs font-bold transition ${
              sunlight
                ? "border-2 border-[#0a1628] bg-white text-[#0a1628]"
                : "border-blue-400/30 bg-[#0d2347] text-[#c8deff] hover:bg-[#112b54]"
            }`}
          >
            <Download className="h-4 w-4" />
            Exportar CSV
          </button>
        </div>

        {error && (
          <div
            role="alert"
            className="rounded-2xl border-2 border-rose-500/60 bg-rose-500/15 p-3.5 text-sm font-semibold text-rose-400"
          >
            {error}
          </div>
        )}

        <div className="grid gap-5 lg:grid-cols-3">
          <form onSubmit={(e) => void handleCalculate(e)} className={`${cardClass} space-y-4`}>
            {/* 1. Operación: Segmented Control */}
            <div>
              <span
                className="mb-1.5 block text-xs font-bold uppercase tracking-wide"
                style={{ color: "var(--apolo-text-muted)" }}
              >
                Operación
              </span>
              <div
                className={`grid grid-cols-2 gap-2 rounded-2xl p-1.5 ${
                  sunlight ? "bg-slate-200" : "bg-[#0a1628]"
                }`}
              >
                {(["BUY", "SELL"] as OperationSide[]).map((side) => (
                  <button
                    key={side}
                    type="button"
                    onClick={() => setOperationSide(side)}
                    className={`min-h-[48px] rounded-xl text-sm font-extrabold transition ${
                      operationSide === side
                        ? "bg-[#1a4fd6] text-white shadow"
                        : sunlight
                          ? "text-slate-700"
                          : "text-[#c8deff]"
                    }`}
                  >
                    {side === "BUY" ? "COMPRA" : "VENTA"}
                  </button>
                ))}
              </div>
            </div>

            {/* 2. Plaza: Pills táctiles */}
            <div>
              <span
                className="mb-1.5 block text-xs font-bold uppercase tracking-wide"
                style={{ color: "var(--apolo-text-muted)" }}
              >
                Plaza
              </span>
              <div className="grid grid-cols-3 gap-2">
                {([
                  ["LA_PAZ", "La Paz"],
                  ["APOLO", "Apolo"],
                  ["MAPIRI", "Mapiri"],
                  ["GUANAY", "Guanay"],
                  ["TEOPONTE", "Teoponte"],
                  ["OTHER", "Otra"],
                ] as const).map(([val, label]) => (
                  <button
                    key={val}
                    type="button"
                    onClick={() => setCityContext(val)}
                    className={`min-h-[48px] rounded-xl border text-sm font-bold transition ${
                      cityContext === val
                        ? "border-[#f0b429] bg-[#f0b429] text-[#0a1628]"
                        : sunlight
                          ? "border-slate-400 bg-white text-[#0a1628]"
                          : "border-blue-500/25 bg-[#0a1628] text-[#c8deff]"
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>
            </div>

            {/* 3. Peso bruto con inputMode="decimal" + chips rápidos */}
            <div className="space-y-2">
              <label
                htmlFor="weight-grams"
                className="block text-xs font-bold uppercase tracking-wide"
                style={{ color: "var(--apolo-text-muted)" }}
              >
                Peso bruto (gramos)
              </label>
              <input
                id="weight-grams"
                type="text"
                inputMode="decimal"
                required
                value={weightGrams}
                onChange={(e) => setWeightGrams(e.target.value)}
                className={inputClass}
              />
              <div className="grid grid-cols-4 gap-2">
                {QUICK_WEIGHTS.map((w) => (
                  <button
                    key={w}
                    type="button"
                    onClick={() => setWeightGrams(w)}
                    className={`min-h-[44px] rounded-xl font-mono text-sm font-bold transition ${
                      weightGrams === w
                        ? "bg-[#1a4fd6] text-white"
                        : sunlight
                          ? "border border-slate-400 bg-slate-100 text-[#0a1628]"
                          : "border border-blue-400/25 bg-[#0a1628] text-[#c8deff]"
                    }`}
                  >
                    {w} g
                  </button>
                ))}
              </div>
            </div>

            {/* 4. Quilataje en 1 toque */}
            <div className="space-y-2">
              <span
                className="block text-xs font-bold uppercase tracking-wide"
                style={{ color: "var(--apolo-text-muted)" }}
              >
                Quilataje
              </span>
              <div className="grid grid-cols-5 gap-2">
                {KARATS.map((k) => (
                  <button
                    key={k}
                    type="button"
                    onClick={() => setKaratCode(k)}
                    className={`min-h-[48px] rounded-xl font-mono text-sm font-extrabold transition ${
                      karatCode === k
                        ? "bg-[#f0b429] text-[#0a1628]"
                        : sunlight
                          ? "border border-slate-400 bg-white text-[#0a1628]"
                          : "border border-blue-400/25 bg-[#0a1628] text-white"
                    }`}
                  >
                    {k}
                  </button>
                ))}
              </div>
            </div>

            {/* 5. Parámetros avanzados colapsables */}
            <button
              type="button"
              onClick={() => setShowAdvanced((v) => !v)}
              className={`flex min-h-[48px] w-full items-center justify-between rounded-xl border px-3.5 text-sm font-semibold ${
                sunlight ? "border-slate-300 text-[#0a1628]" : "border-blue-400/25 text-[#c8deff]"
              }`}
            >
              <span>Pureza exacta, margen ({marginPct}%) y nota</span>
              <ChevronDown
                className={`h-5 w-5 transition ${showAdvanced ? "rotate-180" : ""}`}
              />
            </button>

            {showAdvanced && (
              <div className="grid grid-cols-2 gap-3 pt-1">
                <div>
                  <label
                    htmlFor="sim-purity"
                    className="mb-1 block text-xs font-semibold"
                    style={{ color: "var(--apolo-text-muted)" }}
                  >
                    Pureza medida
                  </label>
                  <input
                    id="sim-purity"
                    type="text"
                    inputMode="decimal"
                    placeholder="0.8950"
                    value={measuredPurity}
                    onChange={(e) => setMeasuredPurity(e.target.value)}
                    className={inputClass}
                  />
                </div>
                <div>
                  <label
                    htmlFor="sim-margin"
                    className="mb-1 block text-xs font-semibold"
                    style={{ color: "var(--apolo-text-muted)" }}
                  >
                    Margen (%)
                  </label>
                  <input
                    id="sim-margin"
                    type="text"
                    inputMode="decimal"
                    value={marginPct}
                    onChange={(e) => setMarginPct(e.target.value)}
                    className={inputClass}
                  />
                </div>
                <div className="col-span-2">
                  <label
                    htmlFor="sim-notes"
                    className="mb-1 block text-xs font-semibold"
                    style={{ color: "var(--apolo-text-muted)" }}
                  >
                    Notas / Cliente
                  </label>
                  <input
                    id="sim-notes"
                    type="text"
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                    placeholder="Referencia de lote o cliente"
                    className={inputClass.replace("font-mono text-lg font-bold", "text-base")}
                  />
                </div>
              </div>
            )}

            <button
              type="submit"
              disabled={busy}
              className="min-h-[56px] w-full rounded-2xl bg-[#1a4fd6] px-4 text-base font-extrabold text-white shadow-lg transition hover:bg-[#3b82f6] active:scale-[0.98] disabled:opacity-60"
            >
              {busy ? "Calculando..." : "CALCULAR PRECIO"}
            </button>
          </form>

          {/* Columna Derecha / Resultado Inmediato <3 seg + Historial */}
          <div className="space-y-5 lg:col-span-2">
            {result && (
              <section
                data-testid="simulation-result"
                className={`rounded-2xl p-5 shadow-lg ${
                  sunlight
                    ? "border-2 border-emerald-700 bg-emerald-50 text-[#0a1628]"
                    : "border-2 border-[#f0b429] bg-[#0d2347] text-white"
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-extrabold uppercase tracking-wider opacity-80">
                    Total Estimado · {result.operation_side === "BUY" ? "Compra" : "Venta"} (
                    {result.city_context})
                  </span>
                  <span className="font-mono text-xs opacity-75">
                    TC: Bs {result.exchange_rate.rate_bob_per_usd}
                  </span>
                </div>

                <p
                  className="mt-2 font-mono text-4xl font-extrabold tabular-nums"
                  style={{ color: sunlight ? "#065f46" : "var(--apolo-gold-text)" }}
                >
                  Bs {result.total_bob}
                </p>

                <div className="mt-4 grid grid-cols-2 gap-3 border-t border-current/15 pt-3 text-sm">
                  <div>
                    <span className="block text-xs opacity-75">Oro fino (24K)</span>
                    <strong className="font-mono text-base">{result.pure_equivalent_grams} g</strong>
                  </div>
                  <div>
                    <span className="block text-xs opacity-75">
                      Teórico/g (margen {result.margin_pct}%)
                    </span>
                    <strong className="font-mono text-base">
                      Bs {result.theoretical_gram_bob}
                    </strong>
                  </div>
                </div>

                {canSave && (
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void handleSaveSimulation()}
                    className="mt-4 flex min-h-[52px] w-full items-center justify-center gap-2 rounded-xl bg-[#f0b429] px-4 text-base font-extrabold text-[#0a1628] transition hover:bg-[#fbbf24] active:scale-[0.98] disabled:opacity-60"
                  >
                    <Save className="h-5 w-5" />
                    {savedFeedback ? "¡Simulación Guardada!" : "Guardar en Historial"}
                  </button>
                )}
              </section>
            )}

            {/* Simulaciones Guardadas: Cards en móvil, tabla en md+ */}
            <div className="space-y-3">
              <h2 className="font-display text-sm font-bold uppercase tracking-wide opacity-85">
                Simulaciones Recientes ({simulations.length})
              </h2>

              <div className="space-y-3 md:hidden">
                {simulations.map((s) => (
                  <article key={s.id} className={cardClass}>
                    <div className="flex items-center justify-between gap-2">
                      <span
                        className={`rounded-lg px-2.5 py-1 text-xs font-extrabold ${
                          s.operation_side === "BUY"
                            ? "bg-emerald-500/20 text-emerald-400"
                            : "bg-amber-500/20 text-[#f0b429]"
                        }`}
                      >
                        {s.operation_side === "BUY" ? "COMPRA" : "VENTA"} · {s.city_context}
                      </span>
                      <span
                        className="font-mono text-lg font-extrabold tabular-nums"
                        style={{ color: "var(--apolo-gold-text)" }}
                      >
                        Bs {s.total_bob}
                      </span>
                    </div>
                    <p
                      className="mt-2 font-mono text-xs"
                      style={{ color: "var(--apolo-text-secondary)" }}
                    >
                      {s.weight_grams} g · Factor {s.purity_factor_used} · TC {s.exchange_rate_used}
                    </p>
                    {s.notes && (
                      <p className="mt-1 text-xs italic opacity-75">"{s.notes}"</p>
                    )}
                  </article>
                ))}
              </div>

              <div
                className={`hidden overflow-hidden rounded-2xl border md:block ${
                  sunlight ? "border-2 border-slate-300 bg-white" : "border-blue-500/25 bg-[#0d2347]"
                }`}
              >
                <table className="w-full text-left text-xs">
                  <thead
                    className="uppercase"
                    style={{
                      backgroundColor: sunlight ? "#f1f5f9" : "#0a1628",
                      color: "var(--apolo-text-muted)",
                    }}
                  >
                    <tr>
                      <th className="px-4 py-3">Lado / Plaza</th>
                      <th className="px-4 py-3">Peso / Pureza</th>
                      <th className="px-4 py-3">Tasa</th>
                      <th className="px-4 py-3 text-right">Total BOB</th>
                    </tr>
                  </thead>
                  <tbody className={sunlight ? "divide-y divide-slate-200" : "divide-y divide-blue-500/15"}>
                    {simulations.map((s) => (
                      <tr key={s.id}>
                        <td className="px-4 py-3 font-semibold">
                          {s.operation_side} · {s.city_context}
                        </td>
                        <td
                          className="px-4 py-3 font-mono"
                          style={{ color: "var(--apolo-text-secondary)" }}
                        >
                          {s.weight_grams}g ({s.purity_factor_used})
                        </td>
                        <td
                          className="px-4 py-3 font-mono"
                          style={{ color: "var(--apolo-text-muted)" }}
                        >
                          {s.exchange_rate_used}
                        </td>
                        <td
                          className="px-4 py-3 text-right font-mono font-bold tabular-nums"
                          style={{ color: "var(--apolo-gold-text)" }}
                        >
                          Bs {s.total_bob}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </div>
      </div>
    </Layout>
  );
}
