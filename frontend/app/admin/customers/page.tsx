"use client";
import Link from "next/link";
import { useState } from "react";
import { useApi, Spinner, StatusPill, Sheet } from "@/components/ui";
import { api } from "@/lib/api";
import { dateTime, ksh } from "@/lib/format";

export default function Customers() {
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const { data, loading, reload } = useApi<any>(`staff/customers/?q=${encodeURIComponent(q)}&status=${status}&page=${page}`);
  const plans = useApi<any[]>("plans/?hotspot=0");
  const sites = useApi<any[]>("staff/sites/");
  const [open, setOpen] = useState(false);
  const [f, setF] = useState({ full_name: "", phone: "", email: "", address: "", plan: "", site: "" });
  const [msg, setMsg] = useState<{ tone: string; text: string } | null>(null);
  async function register(e: React.FormEvent) {
    e.preventDefault(); setMsg(null);
    try {
      const r = await api("staff/register-customer/", { body: f });
      setMsg({ tone: "ok", text: `Registered as ${r.account_number}. They've been sent an SMS to set their password.` });
      setF({ full_name: "", phone: "", email: "", address: "", plan: "", site: "" }); reload();
    } catch (e: any) { setMsg({ tone: "bad", text: e.message }); }
  }
  return (
    <div className="stack">
      <div className="row between"><h1 style={{ fontSize: "1.9rem", margin: 0 }}>Customers</h1><button className="btn" onClick={() => { setOpen(true); setMsg(null); }}>Register customer</button></div>
      <Sheet open={open} onClose={() => setOpen(false)} title="Register a home customer">
        <form className="stack" onSubmit={register}>
          <label className="field"><span>Full name</span><input required value={f.full_name} onChange={(e) => setF({ ...f, full_name: e.target.value })} /></label>
          <label className="field"><span>Phone (M-Pesa)</span><input required inputMode="tel" value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value })} /></label>
          <label className="field"><span>Email (optional)</span><input type="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></label>
          <label className="field"><span>Home address or landmark</span><input value={f.address} onChange={(e) => setF({ ...f, address: e.target.value })} /></label>
          <label className="field"><span>Plan</span><select value={f.plan} onChange={(e) => setF({ ...f, plan: e.target.value })}>
            <option value="">Choose later</option>{(plans.data || []).map((p) => <option key={p.code} value={p.code}>{p.name}, {p.download_mbps} Mbps</option>)}</select></label>
          <label className="field"><span>Tower / site</span><select value={f.site} onChange={(e) => setF({ ...f, site: e.target.value })}>
            <option value="">Not yet</option>{(sites.data || []).map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select></label>
          {msg && <div className={`alert ${msg.tone}`}>{msg.text}</div>}
          <button className="btn accent block">Register</button>
          <small>The customer gets an SMS with their account number and sets their own password by SMS code. Their internet switches on as soon as they pay.</small>
        </form>
      </Sheet>
      <div className="row">
        <input aria-label="Search" placeholder="Name, phone or account number" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} style={{ maxWidth: 360 }} />
        <select aria-label="Status" value={status} onChange={(e) => setStatus(e.target.value)} style={{ width: "auto" }}>
          <option value="">All statuses</option>{["active", "grace", "expired", "pending", "paused", "suspended", "closed"].map((s) => <option key={s}>{s}</option>)}
        </select>
      </div>
      {loading ? <Spinner /> : (
        <>
          <div className="table-wrap" tabIndex={0} role="region" aria-label="Table, scroll sideways for more"><table>
            <thead><tr><th>Account</th><th>Name</th><th>Phone</th><th>Plan</th><th>Status</th><th>Expires</th><th className="num">Wallet</th></tr></thead>
            <tbody>{data?.results.map((c: any) => (
              <tr key={c.id}><td><Link href={`/admin/customers/${c.id}`}>{c.account_number}</Link></td><td>{c.name}</td><td>{c.phone}</td><td>{c.plan || "—"}</td>
                <td><StatusPill status={c.status} /></td><td>{dateTime(c.expires_at)}</td><td className="num">{ksh(c.wallet)}</td></tr>
            ))}</tbody>
          </table></div>
          <div className="row"><small>{data?.total} customers</small>
            <button className="btn ghost small" disabled={page === 1} onClick={() => setPage(page - 1)}>Previous</button>
            <button className="btn ghost small" disabled={page * 50 >= (data?.total || 0)} onClick={() => setPage(page + 1)}>Next</button></div>
        </>
      )}
    </div>
  );
}
