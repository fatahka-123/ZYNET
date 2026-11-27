"use client";
import { useState } from "react";
import { useApi, Spinner, StatusPill } from "@/components/ui";
import { api } from "@/lib/api";

export default function Sites() {
  const { data, loading } = useApi<any[]>("tech/sites/");
  const [open, setOpen] = useState<number | null>(null);
  const [f, setF] = useState({ power_ok: true, links_ok: true, battery_percent: "", notes: "" });
  const [msg, setMsg] = useState("");
  async function save(e: React.FormEvent) {
    e.preventDefault();
    await api(`tech/sites/${open}/check/`, { body: { ...f, battery_percent: f.battery_percent || null } });
    setMsg("Site check saved."); setOpen(null);
  }
  return (
    <div className="stack" style={{ maxWidth: 720 }}>
      <h1 style={{ fontSize: "1.9rem" }}>Site checks</h1>
      {msg && <div className="alert ok">{msg}</div>}
      {loading ? <Spinner /> : (data || []).map((s) => (
        <div key={s.id} className="panel stack" style={{ ["--gap" as any]: "0.5rem" }}>
          <div className="row between"><strong>{s.name}</strong><StatusPill status={s.online ? "online" : "offline"} /></div>
          <small>{s.kind}, {s.power}{s.battery != null ? `, battery ${s.battery}%` : ""}, load {s.load_percent}%</small>
          {open === s.id ? (
            <form className="stack" onSubmit={save}>
              <label className="check"><input type="checkbox" checked={f.power_ok} onChange={(e) => setF({ ...f, power_ok: e.target.checked })} /><span>Power and UPS OK</span></label>
              <label className="check"><input type="checkbox" checked={f.links_ok} onChange={(e) => setF({ ...f, links_ok: e.target.checked })} /><span>Links and cables OK</span></label>
              <label className="field"><span>Battery %</span><input type="number" min={0} max={100} value={f.battery_percent} onChange={(e) => setF({ ...f, battery_percent: e.target.value })} /></label>
              <label className="field"><span>Notes</span><textarea value={f.notes} onChange={(e) => setF({ ...f, notes: e.target.value })} /></label>
              <button className="btn">Save check</button>
            </form>
          ) : <button className="btn ghost small" onClick={() => setOpen(s.id)}>Log a visit</button>}
        </div>
      ))}
    </div>
  );
}
