import { useState } from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { ConvertedHistoryPoint } from "../types/api";

export function GoldPriceChart({ points }: { points: ConvertedHistoryPoint[] }) {
  const [unit, setUnit] = useState<"BOB_GRAM" | "USD_OZ">("BOB_GRAM");

  const chartData = points.map((p) => ({
    time: new Date(p.captured_at_utc).toLocaleString("es-BO", {
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
    }),
    value: unit === "BOB_GRAM" ? Number(p.gram_bob_24k) : Number(p.price_oz_usd),
  }));

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-slate-100">Evolución Histórica</h3>
          <p className="text-xs text-slate-400">
            Serie registrada cada 15 minutos ({points.length} muestras)
          </p>
        </div>
        <div className="flex rounded-lg border border-slate-700 bg-slate-950 p-0.5 text-xs">
          <button
            type="button"
            onClick={() => setUnit("BOB_GRAM")}
            className={`rounded-md px-2.5 py-1 font-medium ${
              unit === "BOB_GRAM" ? "bg-amber-500 text-slate-950" : "text-slate-300"
            }`}
          >
            BOB / gramo 24K
          </button>
          <button
            type="button"
            onClick={() => setUnit("USD_OZ")}
            className={`rounded-md px-2.5 py-1 font-medium ${
              unit === "USD_OZ" ? "bg-amber-500 text-slate-950" : "text-slate-300"
            }`}
          >
            USD / oz troy
          </button>
        </div>
      </div>

      <div className="h-72 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={chartData}>
            <defs>
              <linearGradient id="goldFill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#f59e0b" stopOpacity={0.4} />
                <stop offset="95%" stopColor="#f59e0b" stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
            <XAxis dataKey="time" stroke="#94a3b8" fontSize={11} />
            <YAxis stroke="#94a3b8" fontSize={11} domain={["auto", "auto"]} />
            <Tooltip
              contentStyle={{
                backgroundColor: "#0f172a",
                borderColor: "#334155",
                color: "#f8fafc",
              }}
            />
            <Area
              type="monotone"
              dataKey="value"
              stroke="#f59e0b"
              strokeWidth={2}
              fill="url(#goldFill)"
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
