"use client";
import { useState } from "react";
import { Spinner, useApi } from "@/components/ui";
import { api } from "@/lib/api";
import { dateTime } from "@/lib/format";

const roles = [["technician", "Technician"], ["support", "Support"], ["finance", "Finance"], ["admin", "Admin"]];

/** Admins add and remove team members. New members get an SMS and set their own password by SMS code. */
export default function Team() {
  const { data, loading, error, reload } = useApi<any[]>("staff/team/");
  const [f, setF] = useState({ username: "", name: "", phone: "", email: "", role: "technician" });
  const [msg, setMsg] = useState<{ tone: string; text: string } | null>(null);

  async function add(e: React.FormEvent) {
    e.preventDefault(); setMsg(null);
    try { await api("staff/team/", { body: f }); setMsg({ tone: "ok", text: `${f.name || f.username} added. They've been sent an SMS to set their password.` }); setF({ ...f, username: "", name: "", phone: "", email: "" }); reload(); }
    catch (e: any) { setMsg({ tone: "bad", text: e.message }); }
  }
  async function remove(u: any) {
    if (!window.confirm(`Remove ${u.name || u.username}? They'll be signed out and their open jobs go back to the queue.`)) return;
    try { await api(`staff/team/${u.username}/`, { method: "DELETE" }); setMsg({ tone: "ok", text: `${u.username} removed.` }); reload(); }
    catch (e: any) { setMsg({ tone: "bad", text: e.message }); }
  }
  async function changeRole(u: any, role: string) { await api(`staff/team/${u.username}/`, { method: "PATCH", body: { role } }); reload(); }

  return (
    <div className="stack" style={{ ["--gap" as any]: "1.4rem" }}>
      <h1 style={{ fontSize: "1.9rem" }}>Team</h1>
      {error && <div className="alert bad">{error}</div>}
      {msg && <div className={`alert ${msg.tone}`}>{msg.text}</div>}
      {loading ? <Spinner /> : (
        <div className="table-wrap" tabIndex={0} role="region" aria-label="Table, scroll sideways for more"><table>
          <thead><tr><th>Name</th><th>Username</th><th>Role</th><th>Phone</th><th className="num">Open jobs</th><th>Last sign-in</th><th>Status</th><th /></tr></thead>
          <tbody>{(data || []).map((u) => (
            <tr key={u.username} style={{ opacity: u.active ? 1 : 0.55 }}>
              <td>{u.name || "—"}</td><td>{u.username}</td>
              <td>{u.role === "owner" ? "Owner" : (
                <select aria-label={`Role for ${u.username}`} value={u.role} disabled={!u.active} onChange={(e) => changeRole(u, e.target.value)} style={{ minHeight: 34, width: "auto" }}>
                  {roles.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>)}</td>
              <td>{u.phone || "—"}</td><td className="num">{u.open_jobs}</td><td>{dateTime(u.last_login)}</td>
              <td>{u.active ? "Active" : "Removed"}</td>
              <td>{u.active && u.role !== "owner" && <button className="btn danger small" onClick={() => remove(u)}>Remove</button>}</td>
            </tr>
          ))}</tbody>
        </table></div>
      )}
      <form className="panel grid" style={{ ["--min" as any]: "180px" }} onSubmit={add}>
        <strong style={{ gridColumn: "1 / -1" }}>Add a team member</strong>
        <label className="field"><span>Full name</span><input required value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></label>
        <label className="field"><span>Username</span><input required pattern="[a-z0-9._\-]+" value={f.username} onChange={(e) => setF({ ...f, username: e.target.value.toLowerCase() })} /></label>
        <label className="field"><span>Phone</span><input required inputMode="tel" value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value })} /></label>
        <label className="field"><span>Email (optional)</span><input type="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></label>
        <label className="field"><span>Role</span><select value={f.role} onChange={(e) => setF({ ...f, role: e.target.value })}>{roles.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></label>
        <div className="row" style={{ alignSelf: "end" }}><button className="btn">Add member</button></div>
      </form>
    </div>
  );
}
