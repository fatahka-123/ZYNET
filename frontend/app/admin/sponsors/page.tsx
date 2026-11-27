"use client";
import { useState } from "react";
import { useApi, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { date, ksh } from "@/lib/format";

/** Local businesses pay for free Wi-Fi at your hotspots. You earn per free package given. */
export default function Sponsors() {
  const { data, loading, reload } = useApi<any[]>("staff/sponsors/");
  const plans = useApi<any[]>("plans/?hotspot=1");
  const today = new Date().toISOString().slice(0, 10);
  const [f, setF] = useState({ name: "", message: "", link: "", plan: "", max_claims: "300", price_per_claim: "5", starts_on: today, ends_on: today });
  const [msg, setMsg] = useState<{ tone: string; text: string } | null>(null);
  async function create(e: React.FormEvent) {
    e.preventDefault(); setMsg(null);
    try { await api("staff/sponsors/", { body: f }); setMsg({ tone: "ok", text: `Campaign for ${f.name} is live on the Wi-Fi page.` }); setF({ ...f, name: "", message: "", link: "" }); reload(); }
    catch (e: any) { setMsg({ tone: "bad", text: e.message }); }
  }
  const patch = async (id: number, body: any) => { await api(`staff/sponsors/${id}/`, { method: "PATCH", body }); reload(); };
  const set = (k: string) => (e: any) => setF({ ...f, [k]: e.target.value });
  return (
    <div className="stack" style={{ ["--gap" as any]: "1.4rem" }}>
      <h1 style={{ fontSize: "1.9rem" }}>Sponsored Wi-Fi</h1>
      <p className="muted">A shop, church or brand pays you per free package. People on the Zynet Wi-Fi page see their message and get the package code by SMS (one per phone per day). Campaigns stop automatically when the budget is used.</p>
      {msg && <div className={`alert ${msg.tone}`}>{msg.text}</div>}
      {loading || !data ? <Spinner /> : data.length > 0 && (
        <div className="table-wrap" tabIndex={0} role="region" aria-label="Table, scroll sideways for more"><table>
          <thead><tr><th>Sponsor</th><th>Free package</th><th>Dates</th><th className="num">Seen</th><th className="num">Given</th><th className="num">To invoice</th><th>Status</th><th /></tr></thead>
          <tbody>{data.map((s) => (
            <tr key={s.id}>
              <td><strong>{s.name}</strong><br /><small>{s.message}</small></td>
              <td>{s.plan_name}</td><td>{date(s.starts_on)} to {date(s.ends_on)}</td>
              <td className="num">{s.views}</td><td className="num">{s.claims} / {s.max_claims}<br /><small>{s.conversion}% took it</small></td>
              <td className="num">{ksh(s.amount_due)}</td>
              <td>{s.is_active ? "Live" : "Stopped"}</td>
              <td><span className="row" style={{ flexWrap: "nowrap" }}>
                <button className="btn ghost small" onClick={() => patch(s.id, { is_active: !s.is_active })}>{s.is_active ? "Pause" : "Resume"}</button>
                <button className="btn ghost small" onClick={() => patch(s.id, { add_claims: 100, is_active: true })}>+100</button>
              </span></td>
            </tr>
          ))}</tbody>
        </table></div>
      )}
      <form className="panel grid" style={{ ["--min" as any]: "200px" }} onSubmit={create}>
        <strong style={{ gridColumn: "1 / -1" }}>New campaign</strong>
        <label className="field"><span>Sponsor name</span><input required value={f.name} onChange={set("name")} /></label>
        <label className="field span-2"><span>Message people see (max 160)</span><input required maxLength={160} value={f.message} onChange={set("message")} /></label>
        <label className="field"><span>Sponsor link (optional)</span><input type="url" value={f.link} onChange={set("link")} /></label>
        <label className="field"><span>Free package</span><select required value={f.plan} onChange={set("plan")}><option value="">Choose</option>{(plans.data || []).map((p) => <option key={p.code} value={p.code}>{p.name}</option>)}</select></label>
        <label className="field"><span>Max free packages</span><input type="number" min={1} value={f.max_claims} onChange={set("max_claims")} /></label>
        <label className="field"><span>Sponsor pays per package (KSh)</span><input type="number" min={0} value={f.price_per_claim} onChange={set("price_per_claim")} /></label>
        <label className="field"><span>Starts</span><input type="date" value={f.starts_on} onChange={set("starts_on")} /></label>
        <label className="field"><span>Ends</span><input type="date" value={f.ends_on} onChange={set("ends_on")} /></label>
        <div className="row" style={{ alignSelf: "end" }}><button className="btn">Start campaign</button></div>
      </form>
    </div>
  );
}
