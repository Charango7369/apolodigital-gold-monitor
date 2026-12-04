import type { KaratPrice } from "../types/api";

export function KaratTable({ items }: { items: KaratPrice[] }) {
  return (
    <div className="overflow-hidden rounded-xl border border-slate-800 bg-slate-900/70">
      <div className="border-b border-slate-800 px-4 py-3">
        <h3 className="text-sm font-semibold text-slate-200">
          Referencia por Quilataje y Pureza (BOB / gramo)
        </h3>
      </div>
      <table className="w-full text-left text-sm">
        <thead className="bg-slate-900 text-xs uppercase text-slate-400">
          <tr>
            <th className="px-4 py-2.5">Quilate / Pureza</th>
            <th className="px-4 py-2.5">Factor</th>
            <th className="px-4 py-2.5 text-right">Precio Teórico (BOB/g)</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-800/70">
          {items.map((item) => (
            <tr key={item.code} className="hover:bg-slate-800/40">
              <td className="px-4 py-2.5 font-medium text-slate-100">
                {item.is_measured ? "Pureza Medida" : item.code}
              </td>
              <td className="px-4 py-2.5 font-mono text-slate-300">{item.purity_factor}</td>
              <td className="px-4 py-2.5 text-right font-mono font-semibold text-amber-300">
                Bs {item.price_bob_per_gram}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
