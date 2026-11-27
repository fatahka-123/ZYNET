"use client";
import Link from "next/link";
import { useState } from "react";
import { useApi, Spinner, StatusPill } from "@/components/ui";
import { dateTime, ksh } from "@/lib/format";

export default function Customers() {
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const { data, loading } = useApi<any>(`staff/customers/?q=${encodeURIComponent(q)}&status=${status}&page=${page}`);
  return (
    <div className="stack">
      <h1 style={{ fontSize: "1.9rem" }}>Customers</h1>
      <div className="row">
        <input aria-label="Search" placeholder="Name, phone or account number" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} style={{ maxWidth: 360 }} />
        <select aria-label="Status" value={status} onChange={(e) => setStatus(e.target.value)} style={{ width: "auto" }}>
          <option value="">All statuses</option>{["active", "grace", "expired", "pending", "paused", "suspended"].map((s) => <option key={s}>{s}</option>)}
        </select>
      </div>
      {loading ? <Spinner /> : (
        <>
          <div className="table-wrap"><table>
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
