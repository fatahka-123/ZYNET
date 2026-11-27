"use client";
import { useState } from "react";
import { useApi, Spinner, StatusPill } from "@/components/ui";
import { api } from "@/lib/api";
import { dateTime } from "@/lib/format";

export default function Jobs() {
  const jobs = useApi<any[]>("staff/jobs/");
  const staff = useApi<any[]>("staff/users/");
  const devices = useApi<any[]>("staff/devices/");
  const techs = (staff.data || []).filter((u) => u.role === "technician");
  const [f, setF] = useState({ account_number: "", kind: "install", technician: "", scheduled_for: "", notes: "" });
  const [msg, setMsg] = useState("");

  async function create(e: React.FormEvent) {
    e.preventDefault(); setMsg("");
    try { const r = await api("staff/jobs/", { body: { ...f, scheduled_for: f.scheduled_for || null } }); setMsg(`Job #${r.id} created.`); jobs.reload(); }
    catch (e: any) { setMsg(e.message); }
  }
  async function assign(id: number, technician: string) {
    try { await api(`staff/jobs/${id}/assign/`, { body: { technician } }); jobs.reload(); } catch (e: any) { setMsg(e.message); }
  }

  return (
    <div className="stack" style={{ ["--gap" as any]: "1.5rem" }}>
      <h1 style={{ fontSize: "1.9rem" }}>Field jobs</h1>
      {msg && <div className="alert">{msg}</div>}
      {jobs.loading ? <Spinner /> : (
        <div className="table-wrap" tabIndex={0} role="region" aria-label="Table, scroll sideways for more"><table>
          <thead><tr><th>#</th><th>Type</th><th>Customer</th><th>Address</th><th>When</th><th>Technician</th><th>Status</th></tr></thead>
          <tbody>{(jobs.data || []).map((j) => (
            <tr key={j.id}><td>{j.id}</td><td>{j.kind}</td><td>{j.customer} ({j.account})</td><td>{j.address}</td><td>{dateTime(j.scheduled_for)}</td>
              <td><select aria-label="Technician" value={j.technician || ""} onChange={(e) => assign(j.id, e.target.value)} style={{ minHeight: 34 }}>
                <option value="">Unassigned</option>{techs.map((t) => <option key={t.username} value={t.username}>{t.name || t.username}</option>)}</select></td>
              <td><StatusPill status={j.status} /></td></tr>
          ))}</tbody>
        </table></div>
      )}
      <form className="panel grid" style={{ ["--min" as any]: "170px" }} onSubmit={create}>
        <label className="field"><span>Customer account</span><input required value={f.account_number} onChange={(e) => setF({ ...f, account_number: e.target.value.toUpperCase() })} placeholder="ZN…" /></label>
        <label className="field"><span>Type</span><select value={f.kind} onChange={(e) => setF({ ...f, kind: e.target.value })}>{["install", "repair", "survey", "relocate"].map((k) => <option key={k}>{k}</option>)}</select></label>
        <label className="field"><span>Technician</span><select value={f.technician} onChange={(e) => setF({ ...f, technician: e.target.value })}><option value="">Later</option>{techs.map((t) => <option key={t.username} value={t.username}>{t.name || t.username}</option>)}</select></label>
        <label className="field"><span>When</span><input type="datetime-local" value={f.scheduled_for} onChange={(e) => setF({ ...f, scheduled_for: e.target.value })} /></label>
        <label className="field"><span>Notes</span><input value={f.notes} onChange={(e) => setF({ ...f, notes: e.target.value })} /></label>
        <button className="btn">Create job</button>
      </form>
      <section className="stack">
        <h2>Equipment</h2>
        <div className="table-wrap" tabIndex={0} role="region" aria-label="Table, scroll sideways for more"><table>
          <thead><tr><th>Serial</th><th>Type</th><th>Model</th><th>Status</th><th>Customer</th><th>Managed</th></tr></thead>
          <tbody>{(devices.data || []).map((d) => <tr key={d.serial}><td>{d.serial}</td><td>{d.kind}</td><td>{d.model}</td><td>{d.status}</td><td>{d.customer || "—"}</td><td>{d.managed ? "Yes" : "No"}</td></tr>)}</tbody>
        </table></div>
      </section>
    </div>
  );
}
