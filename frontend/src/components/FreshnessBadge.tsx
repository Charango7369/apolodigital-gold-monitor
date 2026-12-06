import { useSunlightMode } from "../context/ThemeContext";
import type { FreshnessStatus } from "../types/api";

export function FreshnessBadge({
  status,
  ageSeconds,
}: {
  status: FreshnessStatus;
  ageSeconds: number;
}) {
  const { sunlight } = useSunlightMode();
  const minutes = Math.floor(ageSeconds / 60);

  if (status === "STALE") {
    return (
      <span
        data-testid="freshness-badge"
        className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-bold ${
          sunlight
            ? "border-rose-700 bg-rose-100 text-rose-900"
            : "border-rose-500/40 bg-rose-500/15 text-rose-300"
        }`}
      >
        <span className={`h-2 w-2 rounded-full ${sunlight ? "bg-rose-700" : "bg-rose-400"}`} />
        Dato obsoleto ({minutes} min sin actualizar)
      </span>
    );
  }

  if (status === "MARKET_CLOSED") {
    return (
      <span
        data-testid="freshness-badge"
        className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-bold ${
          sunlight
            ? "border-amber-700 bg-amber-100 text-amber-900"
            : "border-amber-500/40 bg-amber-500/15 text-amber-300"
        }`}
      >
        <span className={`h-2 w-2 rounded-full ${sunlight ? "bg-amber-700" : "bg-amber-400"}`} />
        Mercado cerrado (fin de semana)
      </span>
    );
  }

  return (
    <span
      data-testid="freshness-badge"
      className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-bold ${
        sunlight
          ? "border-emerald-700 bg-emerald-100 text-emerald-900"
          : "border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
      }`}
    >
      <span className={`h-2 w-2 rounded-full ${sunlight ? "bg-emerald-700" : "bg-emerald-400"}`} />
      Vigente ({minutes} min)
    </span>
  );
}
