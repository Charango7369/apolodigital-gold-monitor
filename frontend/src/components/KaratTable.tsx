import { useSunlightMode } from "../context/ThemeContext";
import type { KaratPrice } from "../types/api";

export function KaratTable({ items }: { items: KaratPrice[] }) {
  const { sunlight } = useSunlightMode();

  const cardClass = sunlight
    ? "rounded-2xl border-2 border-slate-300 bg-white p-3.5 shadow-sm"
    : "rounded-2xl border border-blue-500/25 bg-[#0d2347] p-3.5";

  return (
    <div className="space-y-3">
      <h3 className="font-display text-sm font-bold uppercase tracking-wide opacity-85">
        Referencia por Quilataje y Pureza (BOB / gramo)
      </h3>

      {/* Vista móvil en cards táctiles (sin tabla horizontal) */}
      <div className="grid grid-cols-2 gap-3 md:hidden">
        {items.map((item) => (
          <div key={item.code} className={cardClass}>
            <div className="flex items-center justify-between gap-1">
              <span className="text-sm font-bold">
                {item.is_measured ? "Pureza Medida" : item.code}
              </span>
              <span
                className="font-mono text-xs"
                style={{ color: "var(--apolo-text-muted)" }}
              >
                {item.purity_factor}
              </span>
            </div>
            <p
              className="mt-1.5 font-mono text-lg font-extrabold tabular-nums"
              style={{ color: "var(--apolo-gold-text)" }}
            >
              Bs {item.price_bob_per_gram}
            </p>
          </div>
        ))}
      </div>

      {/* Vista escritorio en tabla limpia */}
      <div
        className={`hidden overflow-hidden rounded-2xl border md:block ${
          sunlight ? "border-2 border-slate-300 bg-white" : "border-blue-500/25 bg-[#0d2347]"
        }`}
      >
        <table className="w-full text-left text-sm">
          <thead
            className="text-xs uppercase"
            style={{
              backgroundColor: sunlight ? "#f1f5f9" : "#0a1628",
              color: "var(--apolo-text-muted)",
            }}
          >
            <tr>
              <th className="px-4 py-3">Quilate / Pureza</th>
              <th className="px-4 py-3">Factor</th>
              <th className="px-4 py-3 text-right">Precio Teórico (BOB/g)</th>
            </tr>
          </thead>
          <tbody className={sunlight ? "divide-y divide-slate-200" : "divide-y divide-blue-500/15"}>
            {items.map((item) => (
              <tr key={item.code}>
                <td className="px-4 py-3 font-semibold">
                  {item.is_measured ? "Pureza Medida" : item.code}
                </td>
                <td
                  className="px-4 py-3 font-mono"
                  style={{ color: "var(--apolo-text-secondary)" }}
                >
                  {item.purity_factor}
                </td>
                <td
                  className="px-4 py-3 text-right font-mono font-bold tabular-nums"
                  style={{ color: "var(--apolo-gold-text)" }}
                >
                  Bs {item.price_bob_per_gram}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
