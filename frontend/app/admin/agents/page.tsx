"use client";
import { useState } from "react";
import { useApi, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { ksh } from "@/lib/format";

export default function Agents() {
  const { data, loading, reload } = useApi<any[]>("staff/agents/");
  const [f, setF] = useState({ business_name: "", phone: "", location: "" });
  const [topup, setTopup] = useState<Record<number, string>>({});
  const [msg, setMsg] = useState("");
  async function create(e: React.FormEvent) {
    e.preventDefault(); setMsg("");
    try { const r = await api("staff/agents/", { body: f }); setMsg(`Agent created. They sign in with username ${r.login} using an SMS code.`); reload(); } catch (e: any) { setMsg(e.message); }
  }
  async function addFloat(id: number) {
    try { await api(`staff/agents/${id}/topup/`, { body: { amount: topup[id], reference: "cash/M-Pesa received" } }); setTopup({ ...topup, [id]: "" }); reload(); } catch (e: any) { setMsg(e.message); }
  }
  return (
    <div className="stack" style={{ ["--gap" as any]: "1.5rem" }}>
      <h1 style={{ fontSize: "1.9rem" }}>Agents</h1>
      <p className="muted">Agents pre-load float. Each sale uses float minus their commission, so Zynet is always paid up front.</p>
      {msg && <div className="alert">{msg}</div>}
      {loading ? <Spinner /> : (
        <div className="table-wrap" tabIndex={0} role="region" aria-label="Table, scroll sideways for more"><table>
          <thead><tr><th>Agent</th><th>Location</th><th className="num">Sales</th><th className="num">Commission earned</th><th className="num">Float</th><th>Add float</th><th /></tr></thead>
          <tbody>{(data || []).map((a) => (
            <tr key={a.id}><td>{a.business_name}</td><td>{a.location}</td><td className="num">{a.sales}</td><td className="num">{ksh(a.commission_earned)}</td><td className="num">{ksh(a.float)}</td>
              <td><span className="row" style={{ flexWrap: "nowrap" }}><input aria-label="Amount" type="number" value={topup[a.id] || ""} onChange={(e) => setTopup({ ...topup, [a.id]: e.target.value })} style={{ width: 110, minHeight: 34 }} />
                <button className="btn small" disabled={!topup[a.id] || !a.active} onClick={() => addFloat(a.id)}>Add</button></span></td>
              <td>{a.active ? <button className="btn danger small" onClick={async () => {
                if (!window.confirm(`Remove ${a.business_name}? They'll be signed out.`)) return;
                const r = await api(`staff/agents/${a.id}/remove/`, { method: "DELETE" });
                setMsg(`${r.removed} removed. Float to refund: KSh ${Number(r.float_to_refund).toLocaleString()}.`); reload();
              }}>Remove</button> : "Removed"}</td></tr>
          ))}</tbody>
        </table></div>
      )}
      <form className="panel row" onSubmit={create}>
        <input aria-label="Business name" required placeholder="Business name" value={f.business_name} onChange={(e) => setF({ ...f, business_name: e.target.value })} style={{ maxWidth: 240 }} />
        <input aria-label="Phone" required placeholder="Phone" value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value })} style={{ maxWidth: 180 }} />
        <input aria-label="Location" placeholder="Location" value={f.location} onChange={(e) => setF({ ...f, location: e.target.value })} style={{ maxWidth: 200 }} />
        <button className="btn">Add agent</button>
      </form>
    </div>
  );
}
