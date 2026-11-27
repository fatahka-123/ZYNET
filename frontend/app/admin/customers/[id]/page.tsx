"use client";
import { useParams, useRouter } from "next/navigation";
import { useState } from "react";
import { useApi, Spinner, StatusPill } from "@/components/ui";
import { api } from "@/lib/api";
import { dateTime, ksh } from "@/lib/format";

export default function CustomerDetail() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { data: c, reload } = useApi<any>(`staff/customers/${id}/`);
  const sites = useApi<any[]>("staff/sites/");
  const [amount, setAmount] = useState("");
  const [reason, setReason] = useState("");
  const [msg, setMsg] = useState("");
  if (!c) return <Spinner />;
  const act = async (path: string, body?: any) => {
    setMsg("");
    try { await api(`staff/customers/${id}/${path}/`, { body: body || {} }); setMsg("Done."); reload(); } catch (e: any) { setMsg(e.message); }
  };
  return (
    <div className="stack" style={{ ["--gap" as any]: "1.25rem" }}>
      <div className="row between">
        <div><h1 style={{ fontSize: "1.9rem", margin: 0 }}>{c.name}</h1><span className="muted">{c.account_number}, {c.phone}{c.email ? `, ${c.email}` : ""}</span></div>
        {c.subscription && <StatusPill status={c.subscription.status} />}
      </div>
      <div className="grid" style={{ ["--min" as any]: "220px" }}>
        <div className="panel"><small>Plan</small><div className="stat" style={{ fontSize: "1.3rem" }}>{c.subscription?.plan || "None"}</div><small>Until {dateTime(c.subscription?.expires_at)}</small></div>
        <div className="panel"><small>Wallet</small><div className="stat">{ksh(c.wallet)}</div></div>
        <div className="panel stack" style={{ ["--gap" as any]: "0.4rem" }}><small>Tower</small>
          <select value={c.site || ""} onChange={(e) => act("assign_site", { site: e.target.value })} aria-label="Tower">
            <option value="">Not linked</option>{(sites.data || []).map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select>
        </div>
      </div>
      <div className="row">
        <button className="btn danger small" onClick={() => act("suspend", { reason: "staff" })}>Suspend</button>
        <button className="btn small" onClick={() => act("reconnect")}>Reconnect</button>
        <button className="btn danger small" style={{ marginLeft: "auto" }} onClick={async () => {
          if (!window.confirm(`Delete ${c.name}'s account? Their internet stops and they can't sign in. Payment records are kept for accounting.`)) return;
          try { const r = await api(`staff/customers/${id}/delete/`, { method: "DELETE" }); window.alert(r.mode === "deleted" ? "Account deleted." : "Account closed. Personal details removed; payment records kept."); router.push("/admin/customers"); }
          catch (e: any) { setMsg(e.message); }
        }}>Delete account</button>
      </div>
      <form className="panel row" onSubmit={(e) => { e.preventDefault(); act("credit", { amount, reason }); }}>
        <strong>Wallet adjustment</strong>
        <input aria-label="Amount" type="number" placeholder="Amount (negative to deduct)" value={amount} onChange={(e) => setAmount(e.target.value)} style={{ maxWidth: 200 }} />
        <input aria-label="Reason" placeholder="Reason (required)" value={reason} onChange={(e) => setReason(e.target.value)} style={{ maxWidth: 260 }} />
        <button className="btn small" disabled={!amount || !reason}>Apply</button>
      </form>
      {msg && <div className="alert">{msg}</div>}
      <h2>Payments</h2>
      <div className="table-wrap"><table><thead><tr><th>Date</th><th>Channel</th><th>Reference</th><th>Matched by</th><th className="num">Amount</th></tr></thead>
        <tbody>{c.payments.map((p: any) => <tr key={p.id}><td>{dateTime(p.date)}</td><td>{p.provider}</td><td>{p.ref}</td><td>{p.method}</td><td className="num">{ksh(p.amount)}</td></tr>)}</tbody></table></div>
      <h2>Wallet history</h2>
      <div className="table-wrap"><table><thead><tr><th>Date</th><th>Kind</th><th>Reference</th><th className="num">Amount</th></tr></thead>
        <tbody>{c.wallet_entries.map((w: any, i: number) => <tr key={i}><td>{dateTime(w.date)}</td><td>{w.kind}</td><td>{w.ref}</td><td className="num">{ksh(w.amount)}</td></tr>)}</tbody></table></div>
      <h2>Tickets and devices</h2>
      <p>{c.tickets.map((t: any) => `#${t.id} ${t.category} (${t.status})`).join(", ") || "No tickets."}</p>
      <p>{c.devices.map((d: any) => `${d.kind} ${d.model} ${d.serial}`).join(", ") || "No devices."}</p>
    </div>
  );
}
