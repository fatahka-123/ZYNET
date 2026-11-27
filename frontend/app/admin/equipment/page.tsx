"use client";
import Link from "next/link";
import { useApi, Spinner } from "@/components/ui";
import { date, ksh } from "@/lib/format";

export default function EquipmentOverview() {
  const { data, loading } = useApi<any>("staff/equipment/");
  if (loading || !data) return <Spinner />;
  return (
    <div className="stack" style={{ ["--gap" as any]: "1.4rem" }}>
      <h1 style={{ fontSize: "1.9rem" }}>Equipment instalments</h1>
      <p className="muted">Customers pay for routers and outdoor units monthly. Instalments are taken from their wallet automatically; overdue customers get one SMS reminder per due date. Start a plan from a customer's page.</p>
      <div className="grid" style={{ ["--min" as any]: "180px" }}>
        <div className="panel"><small>Still owed</small><div className="stat">{ksh(data.outstanding)}</div></div>
        <div className="panel"><small>Paying now</small><div className="stat">{data.active}</div></div>
        <div className="panel"><small>Overdue</small><div className="stat" style={{ color: data.overdue ? "var(--bad)" : undefined }}>{data.overdue}</div></div>
      </div>
      <div className="table-wrap" tabIndex={0} role="region" aria-label="Table, scroll sideways for more"><table>
        <thead><tr><th>Customer</th><th>Item</th><th className="num">Monthly</th><th>Progress</th><th className="num">Balance</th><th>Next due</th><th>Status</th></tr></thead>
        <tbody>{data.plans.map((e: any) => (
          <tr key={e.id}>
            <td><Link href={`/admin/customers/${e.customer_id}`}>{e.customer}</Link> ({e.account})</td><td>{e.item}</td><td className="num">{ksh(e.monthly)}</td>
            <td style={{ minWidth: 120 }}><div className="progress"><span style={{ width: `${e.progress}%` }} /></div></td>
            <td className="num">{ksh(e.balance)}</td><td style={{ color: e.overdue ? "var(--bad)" : undefined }}>{e.status === "active" ? date(e.next_due) : "—"}</td>
            <td>{e.status === "paid" ? "Paid" : e.overdue ? "Overdue" : e.status === "active" ? "Paying" : e.status}</td>
          </tr>
        ))}</tbody>
      </table></div>
      {data.plans.length === 0 && <p className="muted">No instalment plans yet.</p>}
    </div>
  );
}
