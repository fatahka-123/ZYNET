"use client";
import { useApi, Spinner } from "@/components/ui";

export default function Analytics() {
  const { data, loading } = useApi<any>("staff/analytics/");
  if (loading || !data) return <Spinner />;
  return (
    <div className="stack" style={{ ["--gap" as any]: "1.5rem" }}>
      <h1 style={{ fontSize: "1.9rem" }}>Analytics</h1>
      <section className="stack">
        <h2>Tower capacity</h2>
        <p className="muted">When a tower stays above 85% at peak, add a sector, upgrade the backhaul or add more upstream capacity.</p>
        <div className="table-wrap" tabIndex={0} role="region" aria-label="Table, scroll sideways for more"><table>
          <thead><tr><th>Site</th><th className="num">Customers</th><th>Peak load</th><th>Recommendation</th></tr></thead>
          <tbody>{data.capacity.map((c: any) => (
            <tr key={c.site}><td>{c.site}</td><td className="num">{c.customers}</td>
              <td><span style={{ display: "inline-block", width: 120, height: 8, background: "var(--surface-2)", borderRadius: 4, verticalAlign: "middle" }}>
                <span style={{ display: "block", width: `${Math.min(c.load_percent, 100)}%`, height: 8, borderRadius: 4, background: c.load_percent >= 85 ? "var(--bad)" : c.load_percent >= 60 ? "var(--accent)" : "var(--ok)" }} /></span> {c.load_percent}%</td>
              <td>{c.recommendation}</td></tr>
          ))}</tbody>
        </table></div>
      </section>
      <section className="stack">
        <h2>Customers at risk of leaving</h2>
        <p className="muted">Call them, fix their issue, or send a loyalty coupon before they go.</p>
        {data.churn_risk.length === 0 ? <p>No one at risk right now.</p> : (
          <div className="table-wrap" tabIndex={0} role="region" aria-label="Table, scroll sideways for more"><table>
            <thead><tr><th>Customer</th><th>Phone</th><th>Plan</th><th className="num">Risk</th><th>Why</th></tr></thead>
            <tbody>{data.churn_risk.map((r: any) => (
              <tr key={r.account_number}><td>{r.name} ({r.account_number})</td><td><a href={`tel:+${r.phone}`}>{r.phone}</a></td><td>{r.plan}</td><td className="num">{r.score}</td><td>{r.reasons.join(", ")}</td></tr>
            ))}</tbody>
          </table></div>
        )}
      </section>
    </div>
  );
}
