"use client";
import Link from "next/link";
import { useState } from "react";
import { useApi, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { dateTime, ksh } from "@/lib/format";

/** Customers who paid by bank and typed in the transaction ID. Most are confirmed automatically; these are waiting for a person. */
export default function Claims() {
  const [status, setStatus] = useState("pending");
  const { data, loading, reload } = useApi<any[]>(`staff/claims/?status=${status}`, [status]);
  const [msg, setMsg] = useState<{ tone: string; text: string } | null>(null);
  async function decide(c: any, action: string) {
    let reason = "";
    if (action === "reject") { reason = window.prompt(`Why can't ${c.txn_id} be accepted? The customer gets this by SMS.`, "We couldn't find this transaction on our bank statement") || ""; if (!reason) return; }
    else if (!window.confirm(`Confirm KSh ${Number(c.amount).toLocaleString()} (${c.txn_id}) is on the bank statement? ${c.customer} is credited and switched on.`)) return;
    setMsg(null);
    try { await api(`staff/claims/${c.id}/`, { body: { action, reason } }); setMsg({ tone: "ok", text: action === "verify" ? `${c.customer} credited.` : "Claim declined; the customer was told." }); reload(); }
    catch (e: any) { setMsg({ tone: "bad", text: e.message }); }
  }
  return (
    <div className="stack" style={{ ["--gap" as any]: "1.2rem" }}>
      <div className="row between">
        <h1 style={{ fontSize: "1.9rem", margin: 0 }}>Bank claims</h1>
        <select aria-label="Show" value={status} onChange={(e) => setStatus(e.target.value)} style={{ width: "auto" }}>
          <option value="pending">Waiting</option><option value="verified">Confirmed</option><option value="rejected">Declined</option><option value="all">All</option>
        </select>
      </div>
      <p className="muted">When a customer pays by bank and enters the transaction ID, Zynet checks it straight away against payments received and the bank. Claims it can't confirm yet wait here and are also matched automatically when the bank's notice or statement arrives. Confirm one here only after you've seen it on the statement.</p>
      {msg && <div className={`alert ${msg.tone}`}>{msg.text}</div>}
      {loading || !data ? <Spinner /> : data.length === 0 ? <div className="alert ok">Nothing waiting.</div> : (
        <div className="table-wrap" tabIndex={0} role="region" aria-label="Table, scroll sideways for more"><table>
          <thead><tr><th>When</th><th>Customer</th><th>Bank</th><th>Transaction ID</th><th className="num">Amount</th><th>Status</th><th /></tr></thead>
          <tbody>{data.map((c) => (
            <tr key={c.id}>
              <td>{dateTime(c.created_at)}</td><td><Link href={`/admin/customers/${c.customer_id}`}>{c.customer}</Link> ({c.account})</td>
              <td>{c.provider}</td><td><code>{c.txn_id}</code></td><td className="num">{ksh(c.amount)}</td>
              <td>{c.status === "pending" ? "Waiting" : c.status === "verified" ? "Confirmed" : `Declined: ${c.note}`}</td>
              <td>{c.status === "pending" && <span className="row" style={{ flexWrap: "nowrap" }}>
                <button className="btn small" onClick={() => decide(c, "verify")}>Confirm</button>
                <button className="btn ghost small" onClick={() => decide(c, "reject")}>Decline</button></span>}</td>
            </tr>
          ))}</tbody>
        </table></div>
      )}
    </div>
  );
}
