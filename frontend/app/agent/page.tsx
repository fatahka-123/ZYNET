"use client";
import Link from "next/link";
import { useApi, Spinner } from "@/components/ui";
import { dateTime, ksh } from "@/lib/format";

/** The agent's day at a glance: float, today's takings and who needs a call. */
export default function AgentToday() {
  const { data: a, loading } = useApi<any>("agent/me/");
  if (loading || !a) return <Spinner />;
  return (
    <div className="stack" style={{ ["--gap" as any]: "1.4rem", maxWidth: 860 }}>
      <div><h1 style={{ fontSize: "1.9rem", margin: 0 }}>Habari, {a.business_name}</h1><span className="muted">{a.location}</span></div>
      {a.low_float && <div className="alert bad">Your float is low ({ksh(a.float_balance)}). <Link href="/agent/float">Top up with M-Pesa</Link> so you don't miss sales.</div>}
      <div className="grid" style={{ ["--min" as any]: "150px" }}>
        <Link href="/agent/float" className="panel" style={{ textDecoration: "none" }}><small>Float available</small><div className="stat">{ksh(a.float_balance)}</div><small>Tap to top up</small></Link>
        <div className="panel"><small>Sold today</small><div className="stat">{ksh(a.today.amount)}</div><small>{a.today.count} sale{a.today.count === 1 ? "" : "s"}</small></div>
        <div className="panel"><small>Earned today</small><div className="stat">{ksh(a.today.commission)}</div><small>{ksh(a.week.commission)} this week</small></div>
        <Link href="/agent/customers" className="panel" style={{ textDecoration: "none" }}><small>Customers due in 3 days</small><div className="stat">{a.due_soon}</div><small>Call them to renew</small></Link>
      </div>
      <div className="grid" style={{ ["--min" as any]: "200px" }}>
        <Link className="btn accent block" href="/agent/sell">Sell Wi-Fi</Link>
        <Link className="btn block" href="/agent/renew">Renew a customer</Link>
        <Link className="btn ghost block" href="/agent/signup">Sign up a customer</Link>
      </div>
      <section className="stack">
        <div className="row between"><h2 style={{ margin: 0 }}>Latest sales</h2><Link href="/agent/statement">Full statement</Link></div>
        {a.recent_sales.length === 0 ? <p className="muted">No sales yet. Your first sale shows up here.</p> : (
          <div className="table-wrap" tabIndex={0} role="region" aria-label="Table, scroll sideways for more"><table>
            <thead><tr><th>When</th><th>What</th><th>Reference</th><th className="num">Amount</th><th className="num">You earned</th></tr></thead>
            <tbody>{a.recent_sales.slice(0, 8).map((s: any, i: number) => (
              <tr key={i}><td>{dateTime(s.at)}</td><td>{({ voucher: "Wi-Fi sale", renewal: "Renewal", registration: "New customer", float_topup: "Float top-up" } as any)[s.kind] || s.kind}</td>
                <td>{s.reference.startsWith("voucher:") ? "" : s.reference}</td><td className="num">{ksh(s.amount)}</td><td className="num">{Number(s.commission) ? ksh(s.commission) : ""}</td></tr>
            ))}</tbody>
          </table></div>
        )}
      </section>
    </div>
  );
}
