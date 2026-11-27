"use client";
import { useState } from "react";
import { useApi, Spinner, StatusPill, Sheet } from "@/components/ui";
import { api } from "@/lib/api";
import { dateTime } from "@/lib/format";

export default function Tickets() {
  const [status, setStatus] = useState("");
  const { data, loading, reload } = useApi<any[]>(`staff/tickets/?status=${status}`);
  const staff = useApi<any[]>("staff/users/");
  const [open, setOpen] = useState<any>(null);
  const [reply, setReply] = useState("");
  const [msg, setMsg] = useState("");

  async function update(body: any) {
    setMsg("");
    try { const r = await api(`staff/tickets/${open.id}/`, { body }); setMsg(r.job_id ? `Field visit job #${r.job_id} created.` : "Saved."); setReply(""); reload(); }
    catch (e: any) { setMsg(e.message); }
  }
  return (
    <div className="stack">
      <h1 style={{ fontSize: "1.9rem" }}>Support</h1>
      <select aria-label="Status" value={status} onChange={(e) => setStatus(e.target.value)} style={{ width: "auto" }}>
        <option value="">Open tickets</option>{["open", "in_progress", "waiting", "field_visit", "resolved"].map((s) => <option key={s}>{s}</option>)}
      </select>
      {loading ? <Spinner /> : (
        <div className="table-wrap" tabIndex={0} role="region" aria-label="Table, scroll sideways for more"><table>
          <thead><tr><th>#</th><th>Customer</th><th>Problem</th><th>Photos</th><th>Priority</th><th>Assigned</th><th>Status</th><th>Opened</th></tr></thead>
          <tbody>{(data || []).map((t) => (
            <tr key={t.id} onClick={() => { setOpen(t); setMsg(""); }} style={{ cursor: "pointer" }}>
              <td>{t.id}</td><td>{t.customer} ({t.account})</td><td>{t.category}</td><td>{t.photos.length}</td><td>{t.priority}</td><td>{t.assigned_to || "—"}</td><td><StatusPill status={t.status} /></td><td>{dateTime(t.created_at)}</td>
            </tr>
          ))}</tbody>
        </table></div>
      )}
      <Sheet open={!!open} onClose={() => setOpen(null)} title={open ? `Ticket #${open.id}` : ""}>
        {open && (
          <div className="stack">
            <p><strong>{open.customer}</strong> ({open.account}): {open.description}</p>
            {open.ai_summary && <div className="alert"><strong>AI photo summary:</strong> {open.ai_summary}</div>}
            {open.photos.length > 0 && <div className="row">{open.photos.map((src: string) => (
              <a key={src} href={src} target="_blank" rel="noopener noreferrer">{/* eslint-disable-next-line @next/next/no-img-element */}<img src={src} alt="Customer photo" style={{ width: 96, height: 96, objectFit: "cover", borderRadius: 12 }} /></a>))}</div>}
            {open.diagnosis?.checks && <small>Network Doctor: {open.diagnosis.checks.map((c: any) => `${c[0]}: ${c[1]}`).join(", ")}</small>}
            <div className="row">
              <select aria-label="Status" defaultValue={open.status} onChange={(e) => update({ status: e.target.value })} style={{ width: "auto" }}>
                {["open", "in_progress", "waiting", "field_visit", "resolved"].map((s) => <option key={s}>{s}</option>)}</select>
              <select aria-label="Priority" defaultValue={open.priority} onChange={(e) => update({ priority: e.target.value })} style={{ width: "auto" }}>
                {["low", "normal", "high", "urgent"].map((s) => <option key={s}>{s}</option>)}</select>
              <select aria-label="Assign to" defaultValue="" onChange={(e) => update({ assign_to: e.target.value })} style={{ width: "auto" }}>
                <option value="">Assign to…</option>{(staff.data || []).map((u) => <option key={u.username} value={u.username}>{u.name || u.username} ({u.role})</option>)}</select>
            </div>
            <label className="field"><span>Reply to customer (sent by SMS and in the app)</span><textarea value={reply} onChange={(e) => setReply(e.target.value)} /></label>
            <div className="row">
              <button className="btn" disabled={!reply} onClick={() => update({ reply })}>Send reply</button>
              <button className="btn ghost" onClick={() => update({ book_visit: true })}>Book technician visit</button>
            </div>
            {msg && <div className="alert">{msg}</div>}
          </div>
        )}
      </Sheet>
    </div>
  );
}
