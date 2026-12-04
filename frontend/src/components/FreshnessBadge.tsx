import type { FreshnessStatus } from "../types/api";

export function FreshnessBadge({
  status,
  ageSeconds,
}: {
  status: FreshnessStatus;
  ageSeconds: number;
}) {
  const minutes = Math.floor(ageSeconds / 60);

  if (status === "STALE") {
    return (
      <span
        data-testid="freshness-badge"
        className="inline-flex items-center gap-1.5 rounded-full border border-rose-500/40 bg-rose-500/15 px-3 py-1 text-xs font-semibold text-rose-300"
      >
        <span className="h-2 w-2 rounded-full bg-rose-400" />
        Dato obsoleto ({minutes} min sin actualizar)
      </span>
    );
  }

  if (status === "MARKET_CLOSED") {
    return (
      <span
        data-testid="freshness-badge"
        className="inline-flex items-center gap-1.5 rounded-full border border-amber-500/40 bg-amber-500/15 px-3 py-1 text-xs font-semibold text-amber-300"
      >
        <span className="h-2 w-2 rounded-full bg-amber-400" />
        Mercado cerrado (fin de semana)
      </span>
    );
  }

  return (
    <span
      data-testid="freshness-badge"
      className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/40 bg-emerald-500/15 px-3 py-1 text-xs font-semibold text-emerald-300"
    >
      <span className="h-2 w-2 rounded-full bg-emerald-400" />
      Vigente ({minutes} min)
    </span>
  );
}
