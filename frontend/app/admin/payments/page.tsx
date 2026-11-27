"use client";
import { Suspense, useState } from "react";
import { useSearchParams } from "next/navigation";
import { useApi, Spinner, StatusPill } from "@/components/ui";
import { api } from "@/lib/api";
import { dateTime, ksh } from "@/lib/format";

function Payments() {
  const q = useSearchParams();
  const [status, setStatus] = useState(q.get("status") || "");
  const [search, setSearch] = useState("");
  const { data, loading, reload } = useApi<any[]>(`staff/payments/?status=${status}&q=${encodeURIComponent(search)}`);
  const [assign, setAssign] = useState<Record<number, string>>({});
  const [msg, setMsg] = useState("");

  async function doAssign(id: number) {
    setMsg("");
    try { const r = await api(`payments/unmatched/${id}/assign/`, { body: { account_number: assign[id] } }); setMsg(`Assigned to ${r.customer}. Future payments from this payer will match automatically.`); reload(); }
    catch (e: any) { setMsg(e.message); }
  }
  async function upload(e: React.ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0]; if (!f) return;
    const form = new FormData(); form.append("file", f);
    try { const r = await api("payments/bank/statement/", { form }); setMsg(`Statement processed: ${r.new} new, ${r.duplicates} already recorded, ${r.unmatched} need matching, ${r.errors} unreadable rows.`); reload(); }
    catch (err: any) { setMsg(err.message); }
    e.target.value = "";
  }

  return (
    <div className="stack">
      <h1 style={{ fontSize: "1.9rem" }}>Payments</h1>
      <div className="row">
        <select aria-label="Status" value={status} onChange={(e) => setStatus(e.target.value)} style={{ width: "auto" }}>
          <option value="">All</option><option value="unmatched">Unmatched</option><option value="processed">Processed</option>
        </select>
        <input aria-label="Search" placeholder="Receipt, reference or phone" value={search} onChange={(e) => setSearch(e.target.value)} style={{ maxWidth: 300 }} />
        <label className="btn ghost small" style={{ cursor: "pointer" }}>Upload bank statement (CSV)<input type="file" accept=".csv,text/csv" hidden onChange={upload} /></label>
      </div>
      <small>CSV columns: transaction_id, amount, reference, payer_name (payer_phone optional). Duplicates are ignored automatically.</small>
      {msg && <div className="alert">{msg}</div>}
      {loading ? <Spinner /> : (
        <div className="table-wrap" tabIndex={0} role="region" aria-label="Table, scroll sideways for more"><table>
          <thead><tr><th>Received</th><th>Channel</th><th>Receipt</th><th>Payer</th><th>Reference</th><th>Customer</th><th>Status</th><th className="num">Amount</th></tr></thead>
          <tbody>{(data || []).map((p) => (
            <tr key={p.id}><td>{dateTime(p.date)}</td><td>{p.provider}</td><td>{p.txn}</td><td>{p.payer}</td><td>{p.reference}</td>
              <td>{p.customer || (p.status === "unmatched" ? (
                <span className="row" style={{ flexWrap: "nowrap" }}>
                  <input aria-label="Account number" placeholder="ZN…" value={assign[p.id] || ""} onChange={(e) => setAssign({ ...assign, [p.id]: e.target.value.toUpperCase() })} style={{ width: 110, minHeight: 34 }} />
                  <button className="btn small" onClick={() => doAssign(p.id)} disabled={!assign[p.id]}>Assign</button>
                </span>) : "Hotspot")}</td>
              <td><StatusPill status={p.status} /></td><td className="num">{ksh(p.amount)}</td></tr>
          ))}</tbody>
        </table></div>
      )}
    </div>
  );
}

export default function Page() { return <Suspense><Payments /></Suspense>; }
