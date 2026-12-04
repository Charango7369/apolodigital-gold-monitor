import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Calculator, Download, Save } from "lucide-react";
import { Layout } from "../components/Layout";
import { useAuth } from "../context/AuthContext";
import { commercialService } from "../services/commercialService";
import { ApiError } from "../services/http";
import type {
  CityContext,
  CommercialCalculationOut,
  KaratCode,
  OperationSide,
  SimulationOut,
} from "../types/api";

export function CommercialPage() {
  const { token, activeRole } = useAuth();
  const canSave = activeRole === "OWNER" || activeRole === "ADMIN" || activeRole === "ANALYST";

  const [operationSide, setOperationSide] = useState<OperationSide>("BUY");
  const [cityContext, setCityContext] = useState<CityContext>("LA_PAZ");
  const [weightGrams, setWeightGrams] = useState("10");
  const [karatCode, setKaratCode] = useState<KaratCode>("18K");
  const [measuredPurity, setMeasuredPurity] = useState("");
  const [marginPct, setMarginPct] = useState("2.0");
  const [notes, setNotes] = useState("");

  const [result, setResult] = useState<CommercialCalculationOut | null>(null);
  const [simulations, setSimulations] = useState<SimulationOut[]>([]);
  const [error, setError] = useState<string | null>(null);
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
    weight_grams: weightGrams,
    karat_code: karatCode,
    measured_purity: measuredPurity.trim() ? measuredPurity.trim() : null,
    margin_pct: marginPct.trim() ? marginPct.trim() : null,
    notes: notes.trim() ? notes.trim() : null,
  });

  const handleCalculate = async (e: FormEvent) => {
    e.preventDefault();
    if (!token) return;
    setError(null);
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

  return (
    <Layout>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Calculator className="h-6 w-6 text-amber-400" />
            <div>
              <h1 className="text-2xl font-bold text-white">
                Calculadora y Simulador Comercial
              </h1>
              <p className="text-xs text-slate-400">
                Herramienta de asesoría para La Paz y Apolo (no ejecuta transacciones)
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => void handleExportCsv()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs font-medium text-slate-200 hover:bg-slate-800"
          >
            <Download className="h-4 w-4" />
            Exportar CSV
          </button>
        </div>

        {error && (
          <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-300">
            {error}
          </div>
        )}

        <div className="grid gap-6 lg:grid-cols-3">
          <form
            onSubmit={(e) => void handleCalculate(e)}
            className="space-y-4 rounded-xl border border-slate-800 bg-slate-900/70 p-5"
          >
            <h2 className="text-sm font-semibold text-slate-200">Parámetros de Simulación</h2>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="mb-1 block text-xs text-slate-400">Operación</label>
                <select
                  value={operationSide}
                  onChange={(e) => setOperationSide(e.target.value as OperationSide)}
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                >
                  <option value="BUY">Compra (BUY)</option>
                  <option value="SELL">Venta (SELL)</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs text-slate-400">Plaza</label>
                <select
                  value={cityContext}
                  onChange={(e) => setCityContext(e.target.value as CityContext)}
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                >
                  <option value="LA_PAZ">La Paz</option>
                  <option value="APOLO">Apolo</option>
                  <option value="OTHER">Otra</option>
                </select>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="mb-1 block text-xs text-slate-400">Peso bruto (g)</label>
                <input
                  type="number"
                  step="0.0001"
                  required
                  value={weightGrams}
                  onChange={(e) => setWeightGrams(e.target.value)}
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-sm text-white"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs text-slate-400">Quilataje</label>
                <select
                  value={karatCode}
                  onChange={(e) => setKaratCode(e.target.value as KaratCode)}
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                >
                  <option value="24K">24K (1.0000)</option>
                  <option value="22K">22K (0.9167)</option>
                  <option value="18K">18K (0.7500)</option>
                  <option value="14K">14K (0.5833)</option>
                  <option value="10K">10K (0.4167)</option>
                </select>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="mb-1 block text-xs text-slate-400">
                  Pureza medida (opcional)
                </label>
                <input
                  type="number"
                  step="0.0001"
                  placeholder="ej. 0.8950"
                  value={measuredPurity}
                  onChange={(e) => setMeasuredPurity(e.target.value)}
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-sm text-white"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs text-slate-400">Margen (%)</label>
                <input
                  type="number"
                  step="0.01"
                  value={marginPct}
                  onChange={(e) => setMarginPct(e.target.value)}
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-sm text-white"
                />
              </div>
            </div>

            <div>
              <label className="mb-1 block text-xs text-slate-400">Notas</label>
              <input
                type="text"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Referencia de lote o cliente"
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              />
            </div>

            <div className="flex gap-2">
              <button
                type="submit"
                disabled={busy}
                className="flex-1 rounded-lg bg-amber-500 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-amber-400"
              >
                Calcular
              </button>
              {canSave && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void handleSaveSimulation()}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-amber-500/50 bg-amber-500/15 px-3 py-2 text-sm font-semibold text-amber-300 hover:bg-amber-500/25"
                >
                  <Save className="h-4 w-4" />
                  Guardar
                </button>
              )}
            </div>
          </form>

          <div className="lg:col-span-2 space-y-6">
            {result && (
              <div className="rounded-xl border border-amber-500/30 bg-slate-900/80 p-5">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-3">
                  <span className="text-sm font-semibold text-white">
                    Resultado {result.operation_side} · {result.city_context}
                  </span>
                  <span className="text-xs text-slate-400">
                    {result.exchange_rate.source_label} (Bs {result.exchange_rate.rate_bob_per_usd})
                  </span>
                </div>
                <div className="mt-4 grid gap-4 sm:grid-cols-3">
                  <div>
                    <p className="text-xs text-slate-400">Oro fino equivalente (24K)</p>
                    <p className="font-mono text-lg font-bold text-white">
                      {result.pure_equivalent_grams} g
                    </p>
                  </div>
                  <div>
                    <p className="text-xs text-slate-400">Precio teórico por gramo</p>
                    <p className="font-mono text-lg font-bold text-slate-200">
                      Bs {result.theoretical_gram_bob}
                    </p>
                  </div>
                  <div>
                    <p className="text-xs text-amber-200">Total Estimado (margen {result.margin_pct}%)</p>
                    <p className="font-mono text-2xl font-bold text-amber-300">
                      Bs {result.total_bob}
                    </p>
                  </div>
                </div>
              </div>
            )}

            <div className="overflow-hidden rounded-xl border border-slate-800 bg-slate-900/70">
              <div className="border-b border-slate-800 px-4 py-3">
                <h2 className="text-sm font-semibold text-slate-200">
                  Simulaciones Guardadas ({simulations.length})
                </h2>
              </div>
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-900 uppercase text-slate-400">
                  <tr>
                    <th className="px-4 py-2.5">Lado / Plaza</th>
                    <th className="px-4 py-2.5">Peso / Pureza</th>
                    <th className="px-4 py-2.5">Tasa</th>
                    <th className="px-4 py-2.5 text-right">Total BOB</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800">
                  {simulations.map((s) => (
                    <tr key={s.id} className="hover:bg-slate-800/40">
                      <td className="px-4 py-2.5 text-white">
                        {s.operation_side} · {s.city_context}
                      </td>
                      <td className="px-4 py-2.5 font-mono text-slate-300">
                        {s.weight_grams}g ({s.purity_factor_used})
                      </td>
                      <td className="px-4 py-2.5 font-mono text-slate-400">
                        {s.exchange_rate_used}
                      </td>
                      <td className="px-4 py-2.5 text-right font-mono font-semibold text-amber-300">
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
    </Layout>
  );
}
