import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ClipboardList, Download, RotateCcw, Search } from "lucide-react";
import { Layout } from "../components/Layout";
import { useAuth } from "../context/AuthContext";
import { useSunlightMode } from "../context/ThemeContext";
import { commercialService } from "../services/commercialService";
import { ApiError } from "../services/http";
import type { SimulationOut } from "../types/api";

type HistoryFilter =
  | "ALL"
  | "BUY"
  | "SELL"
  | "LA_PAZ"
  | "APOLO"
  | "MAPIRI"
  | "GUANAY"
  | "TEOPONTE";

const FILTER_OPTIONS: { id: HistoryFilter; label: string }[] = [
  { id: "ALL", label: "Todos" },
  { id: "BUY", label: "Compra" },
  { id: "SELL", label: "Venta" },
  { id: "LA_PAZ", label: "La Paz" },
  { id: "APOLO", label: "Apolo" },
  { id: "MAPIRI", label: "Mapiri" },
  { id: "GUANAY", label: "Guanay" },
  { id: "TEOPONTE", label: "Teoponte" },
];

/** Historial de simulaciones en cards móviles con búsqueda, filtros rápidos y re-cotización. */
export function HistoryPage() {
  const { token } = useAuth();
  const { sunlight } = useSunlightMode();
  const navigate = useNavigate();

  const [items, setItems] = useState<SimulationOut[]>([]);
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<HistoryFilter>("ALL");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      setItems(await commercialService.listSimulations(token));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Error cargando historial");
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void load();
  }, [load]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return items.filter((s) => {
      if (filter === "BUY" && s.operation_side !== "BUY") return false;
      if (filter === "SELL" && s.operation_side !== "SELL") return false;
      if (filter === "LA_PAZ" && s.city_context !== "LA_PAZ") return false;
      if (filter === "APOLO" && s.city_context !== "APOLO") return false;
      if (filter === "MAPIRI" && s.city_context !== "MAPIRI") return false;
      if (filter === "GUANAY" && s.city_context !== "GUANAY") return false;
      if (filter === "TEOPONTE" && s.city_context !== "TEOPONTE") return false;
      if (!q) return true;
      return (
        s.city_context.toLowerCase().includes(q) ||
        s.total_bob.toLowerCase().includes(q) ||
        (s.notes ?? "").toLowerCase().includes(q)
      );
    });
  }, [items, query, filter]);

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

  const handleRequote = (s: SimulationOut) => {
    const params = new URLSearchParams({
      side: s.operation_side,
      city: s.city_context,
      weight: s.weight_grams,
      karat: s.karat_code ?? "18K",
      margin: s.margin_pct,
    });
    if (s.notes) params.set("notes", s.notes);
    navigate(`/simulate?${params.toString()}`);
  };

  const cardClass = sunlight
    ? "rounded-2xl border-2 border-slate-300 bg-white p-4 shadow-sm"
    : "rounded-2xl border border-blue-500/25 bg-[#0d2347] p-4";

  return (
    <Layout>
      <div className="space-y-4">
        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <ClipboardList className="h-6 w-6 text-[#f0b429]" />
            <div>
              <h1 className="font-display text-xl font-extrabold md:text-2xl">
                Historial ({filtered.length})
              </h1>
              <p className="text-xs" style={{ color: "var(--apolo-text-muted)" }}>
                Simulaciones guardadas en campo
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={() => void handleExportCsv()}
            aria-label="Exportar CSV"
            className="inline-flex min-h-[48px] items-center gap-2 rounded-xl bg-[#1a4fd6] px-3.5 text-xs font-bold text-white transition hover:bg-[#3b82f6]"
          >
            <Download className="h-4 w-4" />
            <span>CSV</span>
          </button>
        </div>

        {/* Buscador rápido */}
        <div className="relative">
          <Search
            className="pointer-events-none absolute left-3.5 top-3.5 h-5 w-5"
            style={{ color: "var(--apolo-text-muted)" }}
          />
          <input
            type="search"
            aria-label="Buscar simulaciones"
            placeholder="Buscar por nota, cliente, plaza o monto..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            className={`min-h-[48px] w-full rounded-xl pl-11 pr-4 text-base focus:outline-none ${
              sunlight
                ? "border-2 border-slate-400 bg-white text-[#0a1628] focus:border-[#1d4ed8]"
                : "border border-blue-400/30 bg-[#0d2347] text-white focus:border-[#f0b429]"
            }`}
          />
        </div>

        {/* Chips de filtro rápido */}
        <div className="flex gap-2 overflow-x-auto pb-1">
          {FILTER_OPTIONS.map((opt) => (
            <button
              key={opt.id}
              type="button"
              onClick={() => setFilter(opt.id)}
              className={`min-h-[44px] shrink-0 rounded-xl px-4 text-sm font-bold transition ${
                filter === opt.id
                  ? "bg-[#f0b429] text-[#0a1628]"
                  : sunlight
                    ? "border border-slate-300 bg-white text-slate-700"
                    : "border border-blue-500/20 bg-[#0d2347] text-[#c8deff]"
              }`}
            >
              {opt.label}
            </button>
          ))}
        </div>

        {error && (
          <div
            role="alert"
            className="rounded-2xl border-2 border-rose-500/60 bg-rose-500/15 p-3.5 text-sm font-semibold text-rose-400"
          >
            {error}
          </div>
        )}

        {loading ? (
          <div className={`${cardClass} p-8 text-center text-sm`} style={{ color: "var(--apolo-text-muted)" }}>
            Cargando historial...
          </div>
        ) : filtered.length === 0 ? (
          <div className={`${cardClass} p-8 text-center text-sm`} style={{ color: "var(--apolo-text-muted)" }}>
            No hay simulaciones que coincidan con tu búsqueda.
          </div>
        ) : (
          <div className="grid gap-3 md:grid-cols-2">
            {filtered.map((s) => (
              <article key={s.id} className={`${cardClass} flex flex-col justify-between gap-3`}>
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <span
                      className={`rounded-lg px-2.5 py-1 text-xs font-extrabold ${
                        s.operation_side === "BUY"
                          ? sunlight
                            ? "bg-emerald-100 text-emerald-900"
                            : "bg-emerald-500/20 text-emerald-300"
                          : sunlight
                            ? "bg-amber-100 text-amber-900"
                            : "bg-amber-500/20 text-[#f0b429]"
                      }`}
                    >
                      {s.operation_side === "BUY" ? "COMPRA" : "VENTA"} · {s.city_context}
                    </span>
                    <span
                      className="font-mono text-xl font-extrabold tabular-nums"
                      style={{ color: "var(--apolo-gold-text)" }}
                    >
                      Bs {s.total_bob}
                    </span>
                  </div>

                  <p
                    className="mt-2 font-mono text-sm font-medium"
                    style={{ color: "var(--apolo-text-secondary)" }}
                  >
                    {s.weight_grams} g · {s.karat_code} ({s.purity_factor_used}) · TC{" "}
                    {s.exchange_rate_used}
                  </p>

                  {s.notes && (
                    <p className="mt-1 text-sm italic" style={{ color: "var(--apolo-text-muted)" }}>
                      "{s.notes}"
                    </p>
                  )}

                  <p className="mt-1 text-[11px]" style={{ color: "var(--apolo-text-muted)" }}>
                    {new Date(s.created_at_utc).toLocaleString("es-BO")}
                  </p>
                </div>

                <button
                  type="button"
                  onClick={() => handleRequote(s)}
                  className={`inline-flex min-h-[48px] w-full items-center justify-center gap-2 rounded-xl border text-sm font-bold transition ${
                    sunlight
                      ? "border-2 border-[#0a1628] bg-slate-100 text-[#0a1628] hover:bg-slate-200"
                      : "border-blue-400/30 bg-[#0a1628] text-[#c8deff] hover:bg-[#112b54]"
                  }`}
                >
                  <RotateCcw className="h-4 w-4" />
                  Re-cotizar con precios actuales
                </button>
              </article>
            ))}
          </div>
        )}
      </div>
    </Layout>
  );
}
