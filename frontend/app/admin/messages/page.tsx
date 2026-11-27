"use client";
import { useEffect, useState } from "react";
import { useApi } from "@/components/ui";
import { api } from "@/lib/api";

const presets = [
  ["Planned maintenance", "Zynet: planned maintenance tonight 1am to 3am. Your internet may drop briefly. Asante for your patience."],
  ["Outage fixed", "Zynet: the outage in your area is fixed and you're back online. Days you missed have been added to your account."],
  ["Renewal reminder", "Zynet: your internet renews soon. Pay to Paybill with your account number, or in the Zynet app, to stay connected."],
  ["Offer", "Zynet: upgrade this week and get your first 3 days on the faster plan free. Open the Zynet app, then Plans."],
];

/** Send an SMS (and push/WhatsApp, where customers chose them) to a group of customers. */
export default function Messages() {
  const sites = useApi<any[]>("staff/sites/");
  const plans = useApi<any[]>("plans/?hotspot=0");
  const [audience, setAudience] = useState("all");
  const [count, setCount] = useState<number | null>(null);
  const [text, setText] = useState("");
  const [msg, setMsg] = useState<{ tone: string; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { setCount(null); api(`staff/broadcast/?audience=${encodeURIComponent(audience)}`).then((r) => setCount(r.count)).catch(() => {}); }, [audience]);
  async function send(e: React.FormEvent) {
    e.preventDefault();
    if (!window.confirm(`Send this to ${count} customer${count === 1 ? "" : "s"}?`)) return;
    setBusy(true); setMsg(null);
    try { const r = await api("staff/broadcast/", { body: { audience, message: text } }); setMsg({ tone: "ok", text: `Sent to ${r.sent} customers.` }); setText(""); }
    catch (e: any) { setMsg({ tone: "bad", text: e.message }); } finally { setBusy(false); }
  }
  const segments = Math.max(1, Math.ceil(text.length / 160));
  return (
    <form className="stack" style={{ maxWidth: 720, ["--gap" as any]: "1.1rem" }} onSubmit={send}>
      <h1 style={{ fontSize: "1.9rem", margin: 0 }}>Messages</h1>
      <p className="muted">Tell customers about maintenance, outages, offers or renewals. Each message is logged on the customer's page.</p>
      <label className="field"><span>Send to</span>
        <select value={audience} onChange={(e) => setAudience(e.target.value)}>
          <option value="all">Every customer</option><option value="active">Customers with active internet</option>
          <option value="due_soon">Customers due to renew in 3 days</option><option value="expired">Customers whose internet has expired</option>
          <optgroup label="At a site">{(sites.data || []).map((s) => <option key={s.id} value={`site:${s.id}`}>{s.name}</option>)}</optgroup>
          <optgroup label="On a plan">{(plans.data || []).map((p) => <option key={p.code} value={`plan:${p.code}`}>{p.name}</option>)}</optgroup>
        </select></label>
      <small>{count === null ? "Counting…" : `${count} customer${count === 1 ? "" : "s"} will get this.`}</small>
      <div className="row">{presets.map(([l, t]) => <button type="button" key={l} className="chip" onClick={() => setText(t)}>{l}</button>)}</div>
      <label className="field"><span>Message</span><textarea required minLength={5} maxLength={480} rows={5} value={text} onChange={(e) => setText(e.target.value)} /></label>
      <small>{text.length} characters, {segments} SMS each.</small>
      {msg && <div className={`alert ${msg.tone}`}>{msg.text}</div>}
      <button className="btn accent" disabled={busy || !count}>{busy ? "Sending…" : `Send to ${count ?? "…"} customers`}</button>
    </form>
  );
}
