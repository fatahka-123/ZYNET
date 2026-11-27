"use client";
import Link from "next/link";
import { useApi, Spinner, ErrorNote } from "@/components/ui";
import { ksh } from "@/lib/format";

/** Always plots 30 days, so quiet days show as gaps instead of stretching the few busy ones. */
function Bars({ rows, value, label, format = (n: number) => String(n) }: { rows: any[]; value: (r: any) => number; label: string; format?: (n: number) => string }) {
  const byDay = new Map(rows.map((r) => [String(r.day).slice(0, 10), value(r)]));
  const days = Array.from({ length: 30 }, (_, i) => {
    const d = new Date(Date.now() - (29 - i) * 864e5).toISOString().slice(0, 10);
    return { day: d, v: byDay.get(d) || 0 };
  });
  const max = Math.max(1, ...days.map((d) => d.v));
  const total = days.reduce((s, d) => s + d.v, 0);
  return (
    <>
      <div className="bars" role="img" aria-label={`${label}: total ${format(total)}`}>
        {days.map((d) => <span key={d.day} style={{ height: `${(d.v / max) * 100}%` }} title={`${d.day}: ${format(d.v)}`} />)}
      </div>
      <small>Total {format(total)}{total === 0 ? ". Nothing yet in this period." : ""}</small>
    </>
  );
}

export default function Overview() {
  const { data: d, error, loading } = useApi<any>("staff/dashboard/");
  if (loading) return <Spinner />;
  if (error || !d) return <ErrorNote message={error} />;
  const crit = d.alerts?.critical || 0;
  const tiles: [string, any, string?][] = [
    ["Alerts needing attention", d.alerts?.open || 0, "/admin/alerts"],
    ["Active subscribers", `${d.active} / ${d.subscribers}`],
    ["Monthly recurring revenue", ksh(d.mrr)],
    ["Paid today", `${ksh(d.payments_today.total)}`, `${d.payments_today.count} payments`],
    ["Unmatched payments", d.unmatched_payments, "/admin/payments?status=unmatched"],
    ["Open tickets", d.open_tickets, "/admin/tickets"],
    ["Pause requests", d.pause_requests, "/admin/pauses"],
    ["Outages", d.open_incidents, "/admin/network"],
    ["Sites online", `${d.sites.online} / ${d.sites.online + d.sites.offline}`],
    ["Jobs today", d.jobs_today, "/admin/jobs"],
  ];
  return (
    <div className="stack" style={{ ["--gap" as any]: "1.25rem" }}>
      <div className="row between"><h1 style={{ fontSize: "1.9rem", margin: 0 }}>Overview</h1><Link className="btn ghost small" href="/admin/noc">Open live network</Link></div>
      {crit > 0 && <div className="alert bad"><strong>{crit} critical alert{crit > 1 ? "s" : ""}.</strong> <Link href="/admin/alerts">See what needs attention</Link></div>}
      <div className="grid" style={{ ["--min" as any]: "200px" }}>
        {tiles.map(([label, value, extra]) => (
          <div key={label} className="panel">
            <small>{label}</small>
            <div className="stat">{value}</div>
            {extra && (extra.startsWith("/") ? <Link href={extra}>Open</Link> : <small>{extra}</small>)}
          </div>
        ))}
      </div>
      <div className="grid" style={{ ["--min" as any]: "320px" }}>
        <div className="panel stack"><strong>Revenue, last 30 days</strong><Bars rows={d.revenue_30d} value={(r) => Number(r.total)} label="Daily revenue for the last 30 days" format={ksh} /></div>
        <div className="panel stack"><strong>New customers, last 30 days</strong><Bars rows={d.signups_30d} value={(r) => r.count} label="Daily sign-ups for the last 30 days" /></div>
      </div>
      <div className="panel stack">
        <strong>Subscriptions by status</strong>
        <p style={{ margin: 0 }}>{d.active} online, {d.grace} in grace, {d.expired} expired, {d.paused} paused. {d.active_vouchers} hotspot vouchers in use.</p>
        <p className="muted" style={{ margin: 0 }}>Most popular: {d.plan_mix.map((p: any) => `${p.plan__name} (${p.n})`).join(", ") || "none yet"}</p>
      </div>
    </div>
  );
}
