import { euro } from "../lib/api";

/** Spending for the last six months. Every bar carries its value, so it needs no axis. */
export function MonthlySpend({ data }: { data: Record<string, number> }) {
  const now = new Date();
  const months = Array.from({ length: 6 }, (_, i) => {
    const d = new Date(now.getFullYear(), now.getMonth() - 5 + i, 1);
    const key = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
    return {
      key, value: data[key] ?? 0,
      short: d.toLocaleDateString("en-IE", { month: "short" }),
      long: d.toLocaleDateString("en-IE", { month: "long", year: "numeric" }),
    };
  });
  const top = Math.max(...months.map((m) => m.value), 1);
  return (
    <ol className="grid grid-cols-6 gap-3">
      {months.map((m) => (
        <li key={m.key} title={`${m.long}: ${euro(m.value)}`} className="group text-center">
          <div className="flex h-44 flex-col justify-end border-b border-quiet">
            <span className="text-sm tabular-nums">{m.value ? `€${Math.round(m.value)}` : "€0"}</span>
            <div className="mx-auto w-full max-w-10 rounded-t bg-sign group-hover:bg-sign-dark" style={{ height: `${(m.value / top) * 85}%` }} />
          </div>
          <span className="text-sm text-quiet">{m.short}</span>
        </li>
      ))}
    </ol>
  );
}

export function CategorySpend({ data }: { data: Record<string, number> }) {
  const rows = Object.entries(data).sort((a, b) => b[1] - a[1]);
  const top = Math.max(...rows.map((r) => r[1]), 1);
  return (
    <ul className="grid gap-3">
      {rows.map(([name, value]) => (
        <li key={name} title={`${name}: ${euro(value)}`} className="group">
          <div className="flex justify-between"><span>{name}</span><span className="tabular-nums">{euro(value)}</span></div>
          <div className="h-2.5 rounded-r bg-sign group-hover:bg-sign-dark" style={{ width: `${(value / top) * 100}%` }} />
        </li>
      ))}
    </ul>
  );
}
