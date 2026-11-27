"use client";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useState } from "react";
import { useApi, Spinner, StatusPill } from "@/components/ui";
import { api } from "@/lib/api";
import { date, dateTime, ksh } from "@/lib/format";

/** Put a router or outdoor unit on monthly instalments, collected automatically from the wallet. */
function EquipmentPlans({ id }: { id: string }) {
  const { data, reload } = useApi<any[]>(`staff/customers/${id}/equipment/`);
  const [f, setF] = useState({ item: "Wi-Fi 6 router", total: "6000", deposit: "0", months: "3" });
  const [msg, setMsg] = useState("");
  const monthly = Math.ceil((Number(f.total) - Number(f.deposit || 0)) / Math.max(1, Number(f.months)));
  async function add(e: React.FormEvent) {
    e.preventDefault(); setMsg("");
    try { await api(`staff/customers/${id}/equipment/`, { body: f }); setMsg("Instalment plan started. The customer was told by SMS."); reload(); }
    catch (e: any) { setMsg(e.message); }
  }
  return (
    <section className="stack">
      <h2>Equipment on instalments</h2>
      {(data || []).map((e) => (
        <div key={e.id} className="panel row between">
          <span><strong>{e.item}</strong>: {ksh(e.paid)} of {ksh(e.total)} paid{e.status === "active" ? `, next ${ksh(e.monthly)} due ${date(e.next_due)}` : ""}</span>
          <span className="pill">{e.status === "paid" ? "Fully paid" : e.status}</span>
        </div>
      ))}
      <form className="panel row" onSubmit={add}>
        <input aria-label="Item" value={f.item} onChange={(e) => setF({ ...f, item: e.target.value })} style={{ maxWidth: 200 }} />
        <label className="row" style={{ gap: 6 }}>Price <input aria-label="Price" type="number" min={1} value={f.total} onChange={(e) => setF({ ...f, total: e.target.value })} style={{ maxWidth: 110 }} /></label>
        <label className="row" style={{ gap: 6 }}>Deposit <input aria-label="Deposit" type="number" min={0} value={f.deposit} onChange={(e) => setF({ ...f, deposit: e.target.value })} style={{ maxWidth: 100 }} /></label>
        <label className="row" style={{ gap: 6 }}>Months <input aria-label="Months" type="number" min={1} max={24} value={f.months} onChange={(e) => setF({ ...f, months: e.target.value })} style={{ maxWidth: 80 }} /></label>
        <button className="btn small">Start plan ({ksh(monthly || 0)}/month)</button>
      </form>
      {msg && <div className="alert">{msg}</div>}
    </section>
  );
}

/** Live status, 30-day usage, plan change and a direct message: everything support needs on one screen. */
function CustomerTools({ id, onChanged }: { id: string; onChanged: () => void }) {
  const { data: x, reload } = useApi<any>(`staff/customers/${id}/extra/`);
  const plans = useApi<any[]>("plans/?hotspot=0");
  const [plan, setPlan] = useState("");
  const [text, setText] = useState("");
  const [note, setNote] = useState("");
  if (!x) return null;
  const max = Math.max(1, ...x.usage.map((d: any) => d.down_gb + d.up_gb));
  async function changePlan() {
    if (!plan) return; setNote("");
    try { const r = await api(`staff/customers/${id}/change-plan/`, { body: { plan } }); setNote(`Plan changed to ${r.plan}. The customer was told by SMS.`); onChanged(); }
    catch (e: any) { setNote(e.message); }
  }
  async function send(e: React.FormEvent) {
    e.preventDefault(); setNote("");
    try { await api(`staff/customers/${id}/message/`, { body: { message: text } }); setText(""); setNote("Message sent."); reload(); }
    catch (e: any) { setNote(e.message); }
  }
  return (
    <>
      <div className="grid" style={{ ["--min" as any]: "300px" }}>
        <div className="panel stack" style={{ ["--gap" as any]: "0.5rem" }}>
          <div className="row between"><strong>Usage, last 30 days</strong><small>{x.total_gb} GB</small></div>
          <div className="bars" role="img" aria-label={`Daily data use, ${x.total_gb} GB in 30 days`}>
            {x.usage.map((d: any) => <span key={d.date} title={`${d.date}: ${(d.down_gb + d.up_gb).toFixed(1)} GB`} style={{ height: `${((d.down_gb + d.up_gb) / max) * 100}%` }} />)}
          </div>
          {x.online ? <div className="alert ok">Online now at {x.live.ip}: {x.live.down_mbps} Mbps down, {x.live.up_mbps} Mbps up.</div> : <small className="muted">Not online right now.</small>}
          {x.link && <small>Router: <strong>{x.link.label}</strong>{x.link.signal_dbm != null ? `, signal ${x.link.signal_dbm} dBm${x.link.ccq ? ` (${x.link.ccq}% quality)` : ""}` : ""}{x.link.reconnects_24h ? `, ${x.link.reconnects_24h} reconnections in 24h` : ""}. <Link href="/admin/routers">All routers</Link></small>}
        </div>
        <div className="panel stack" style={{ ["--gap" as any]: "0.6rem" }}>
          <strong>Change plan</strong>
          <div className="row" style={{ flexWrap: "nowrap" }}>
            <select aria-label="New plan" value={plan} onChange={(e) => setPlan(e.target.value)}>
              <option value="">Choose a plan</option>{(plans.data || []).map((p) => <option key={p.code} value={p.code}>{p.name}, {p.download_mbps} Mbps, KSh {Number(p.price).toLocaleString()}</option>)}
            </select>
            <button className="btn small" disabled={!plan} onClick={changePlan}>Change</button>
          </div>
          <small className="muted">Applies now. Time already paid is kept.</small>
          <form className="stack" style={{ ["--gap" as any]: "0.4rem" }} onSubmit={send}>
            <strong>Send a message</strong>
            <textarea aria-label="Message to customer" rows={2} maxLength={480} placeholder="Type an SMS to this customer" value={text} onChange={(e) => setText(e.target.value)} />
            <button className="btn small" style={{ alignSelf: "start" }} disabled={text.trim().length < 2}>Send SMS</button>
          </form>
          {note && <div className="alert">{note}</div>}
        </div>
      </div>
      {x.claims.length > 0 && <p><strong>Bank claims:</strong> {x.claims.map((c: any) => `${c.txn_id} KSh ${Number(c.amount).toLocaleString()} (${c.status})`).join(", ")}</p>}
      <details className="panel">
        <summary><strong>Messages sent to this customer ({x.messages.length})</strong></summary>
        <div className="table-wrap" tabIndex={0} role="region" aria-label="Table, scroll sideways for more" style={{ marginTop: 10 }}><table>
          <thead><tr><th>When</th><th>Type</th><th>Channel</th><th>Message</th><th>Status</th></tr></thead>
          <tbody>{x.messages.map((m: any, i: number) => <tr key={i}><td>{dateTime(m.at)}</td><td>{m.kind.replace(/_/g, " ")}</td><td>{m.channel}</td><td style={{ maxWidth: 420 }}>{m.body}</td><td>{m.status}</td></tr>)}</tbody>
        </table></div>
      </details>
    </>
  );
}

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
      <CustomerTools id={id} onChanged={reload} />
      <form className="panel row" onSubmit={(e) => { e.preventDefault(); act("credit", { amount, reason }); }}>
        <strong>Wallet adjustment</strong>
        <input aria-label="Amount" type="number" placeholder="Amount (negative to deduct)" value={amount} onChange={(e) => setAmount(e.target.value)} style={{ maxWidth: 200 }} />
        <input aria-label="Reason" placeholder="Reason (required)" value={reason} onChange={(e) => setReason(e.target.value)} style={{ maxWidth: 260 }} />
        <button className="btn small" disabled={!amount || !reason}>Apply</button>
      </form>
      {msg && <div className="alert">{msg}</div>}
      <h2>Payments</h2>
      <div className="table-wrap" tabIndex={0} role="region" aria-label="Table, scroll sideways for more"><table><thead><tr><th>Date</th><th>Channel</th><th>Reference</th><th>Matched by</th><th className="num">Amount</th></tr></thead>
        <tbody>{c.payments.map((p: any) => <tr key={p.id}><td>{dateTime(p.date)}</td><td>{p.provider}</td><td>{p.ref}</td><td>{p.method}</td><td className="num">{ksh(p.amount)}</td></tr>)}</tbody></table></div>
      <h2>Wallet history</h2>
      <div className="table-wrap" tabIndex={0} role="region" aria-label="Table, scroll sideways for more"><table><thead><tr><th>Date</th><th>Kind</th><th>Reference</th><th className="num">Amount</th></tr></thead>
        <tbody>{c.wallet_entries.map((w: any, i: number) => <tr key={i}><td>{dateTime(w.date)}</td><td>{w.kind}</td><td>{w.ref}</td><td className="num">{ksh(w.amount)}</td></tr>)}</tbody></table></div>
      <EquipmentPlans id={id} />
      <h2>Tickets and devices</h2>
      <p>{c.tickets.map((t: any) => `#${t.id} ${t.category} (${t.status})`).join(", ") || "No tickets."}</p>
      <p>{c.devices.map((d: any) => `${d.kind} ${d.model} ${d.serial}`).join(", ") || "No devices."}</p>
    </div>
  );
}
