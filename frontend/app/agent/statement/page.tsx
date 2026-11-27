"use client";
import { useState } from "react";
import { useApi, Spinner } from "@/components/ui";
import { date, dateTime, ksh } from "@/lib/format";

/** Commission statement: what you sold and earned, by day, printable. */
export default function Statement() {
  const [days, setDays] = useState(30);
  const [all, setAll] = useState(false);
  const { data: d, loading } = useApi<any>(`agent/sales/?days=${days}`, [days]);
  if (loading || !d) return <Spinner />;
  const max = Math.max(1, ...d.daily.map((x: any) => Number(x.commission)));
  return (
    <div className="stack" style={{ ["--gap" as any]: "1.4rem", maxWidth: 900 }}>
      <div className="row between">
        <h1 style={{ fontSize: "1.9rem", margin: 0 }}>Sales and commission</h1>
        <div className="row no-print">
          <select aria-label="Period" value={days} onChange={(e) => setDays(Number(e.target.value))} style={{ width: "auto" }}>
            <option value={1}>Today</option><option value={7}>Last 7 days</option><option value={30}>Last 30 days</option><option value={90}>Last 90 days</option>
          </select>
          <button className="btn ghost small" onClick={() => window.print()}>Print</button>
        </div>
      </div>
      <div className="grid" style={{ ["--min" as any]: "170px" }}>
        <div className="panel"><small>Sales</small><div className="stat">{ksh(d.totals.amount)}</div><small>{d.totals.count} transactions</small></div>
        <div className="panel"><small>Commission earned</small><div className="stat">{ksh(d.totals.commission)}</div></div>
        <div className="panel"><small>Float added</small><div className="stat">{ksh(d.float_added)}</div></div>
      </div>
      {days > 1 && (
        <section className="panel stack">
          <strong>Commission per day</strong>
          <div className="row" style={{ alignItems: "end", gap: 2, height: 120, flexWrap: "nowrap" }} role="img" aria-label="Commission per day">
            {d.daily.map((x: any) => <div key={x.date} title={`${date(x.date)}: ${ksh(x.commission)}`} style={{ flex: 1, height: `${Math.max(2, (Number(x.commission) / max) * 100)}%`, background: Number(x.commission) ? "var(--accent)" : "var(--surface-2)", borderRadius: 3 }} />)}
          </div>
          <div className="row between"><small>{date(d.daily[0].date)}</small><small>{date(d.daily[d.daily.length - 1].date)}</small></div>
        </section>
      )}
      <div className="grid" style={{ ["--min" as any]: "170px" }}>
        {Object.entries({ voucher: "Wi-Fi sales", renewal: "Renewals", registration: "Sign-ups" }).map(([k, l]) => (
          <div key={k} className="panel"><small>{l}</small><div className="stat" style={{ fontSize: "1.4rem" }}>{d.by_kind[k]?.count || 0}</div>{k !== "registration" && <small>{ksh(d.by_kind[k]?.commission || 0)} earned</small>}</div>
        ))}
      </div>
      <div className="table-wrap" tabIndex={0} role="region" aria-label="Table, scroll sideways for more"><table>
        <thead><tr><th>When</th><th>What</th><th>Reference</th><th className="num">Amount</th><th className="num">Commission</th></tr></thead>
        <tbody>{(all ? d.sales : d.sales.slice(0, 30)).map((s: any, i: number) => <tr key={i}><td>{dateTime(s.at)}</td><td>{s.label}</td><td>{s.reference.startsWith("voucher:") ? "" : s.reference}</td><td className="num">{ksh(s.amount)}</td><td className="num">{Number(s.commission) ? ksh(s.commission) : ""}</td></tr>)}</tbody>
      </table></div>
      {!all && d.sales.length > 30 && <button className="btn ghost no-print" onClick={() => setAll(true)}>Show all {d.sales.length} transactions</button>}
    </div>
  );
}
